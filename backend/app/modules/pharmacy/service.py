"""Business rules for pharmacy; the only place other modules may call.

Phase: 4 (the checkout question), 7 (upload and pharmacist review)

A prescription medicine can only be ordered with an approved prescription that has not ended and
covers it. Files are private: only the owner, pharmacists and admins get 5 minute links. They are
removed 2 years after the prescription ended (or was rejected); the record stays.
"""

import uuid
from datetime import UTC, date, datetime, timedelta
from zoneinfo import ZoneInfo

from app.core import events
from app.core.company import get_company
from app.core.config import get_settings
from app.core.pagination import CursorPage, decode_keyset, encode_keyset
from app.core.private_files import (
    DOCUMENTS,
    FileLink,
    accept_upload,
    signed_link,
    upload_link,
)
from app.integrations.storage import get_storage
from app.modules.admin.schemas import Staff
from app.modules.admin.service import AdminService
from app.modules.pharmacy.exceptions import (
    AlreadyDecided,
    InvalidExpiry,
    PrescriptionNotFound,
    TooManyWaiting,
)
from app.modules.pharmacy.models import Prescription, PrescriptionReview
from app.modules.pharmacy.repository import PharmacyRepository
from app.modules.pharmacy.schemas import (
    PRESCRIPTION_MAX_BYTES,
    ApproveIn,
    PrescriptionDetail,
    PrescriptionIn,
    PrescriptionOut,
    StaffPrescriptionDetail,
    StaffPrescriptionRow,
    UploadIn,
)
from app.modules.users.service import UsersService

# Published after a decision: {"phone", "text"}.
PRESCRIPTION_DECIDED = "prescription_decided"
MAX_WAITING = 5
KEEP_FILES = timedelta(days=730)


def utcnow() -> datetime:
    """One clock for the module (tests freeze it)."""
    return datetime.now(UTC)


def today() -> date:
    return utcnow().astimezone(ZoneInfo(get_settings().TIMEZONE)).date()


def _after(cursor: str | None) -> tuple[datetime, uuid.UUID] | None:
    if not cursor:
        return None
    value, last_id = decode_keyset(cursor)
    return datetime.fromisoformat(value), uuid.UUID(last_id)


def _next(rows: list[Prescription], limit: int) -> str | None:
    if len(rows) <= limit:
        return None
    last = rows[limit - 1]
    return encode_keyset(last.created_at.isoformat(), str(last.id))


class PharmacyService:
    """The only file other modules may import from this module."""

    def __init__(self, repo: PharmacyRepository, users: UsersService, admin: AdminService) -> None:
        self.repo = repo
        self.users = users
        self.admin = admin

    # ------------------------------------------------------------------ checkout
    async def approved_prescriptions(
        self, user_id: uuid.UUID, product_ids: list[uuid.UUID]
    ) -> dict[uuid.UUID, uuid.UUID]:
        """{product_id: prescription_id} for the medicines this person may buy now."""
        if not product_ids:
            return {}
        rows = await self.repo.valid(user_id, today())
        out: dict[uuid.UUID, uuid.UUID] = {}
        for product_id in product_ids:
            for row in rows:
                allowed = row.allowed_product_ids
                if allowed is None or str(product_id) in allowed:
                    out[product_id] = row.id
                    break
        return out

    # ------------------------------------------------------------------ the customer
    @staticmethod
    def _prefix(user_id: uuid.UUID) -> str:
        return f"private/prescriptions/{user_id}/"

    async def upload_url(self, user_id: uuid.UUID, data: UploadIn) -> FileLink:
        return await upload_link(
            self._prefix(user_id),
            data.content_type,
            data.size_bytes,
            PRESCRIPTION_MAX_BYTES,
            DOCUMENTS,
        )

    async def submit(self, user_id: uuid.UUID, data: PrescriptionIn) -> PrescriptionOut:
        if await self.repo.waiting_count(user_id) >= MAX_WAITING:
            raise TooManyWaiting
        keys = [
            await accept_upload(self._prefix(user_id), key, PRESCRIPTION_MAX_BYTES)
            for key in dict.fromkeys([data.file_key, *data.extra_file_keys])
        ]
        row = Prescription(
            user_id=user_id,
            file_key=keys[0],
            extra_keys=keys[1:],
            file_type="application/pdf" if keys[0].endswith(".pdf") else "image",
            status="pending",
            patient_name=data.patient_name,
            notes=data.notes.strip(),
        )
        await self.repo.add(row)
        return self._out(row)

    async def mine(
        self, user_id: uuid.UUID, cursor: str | None, limit: int
    ) -> CursorPage[PrescriptionOut]:
        rows = await self.repo.of_user(user_id, _after(cursor), limit + 1)
        return CursorPage(
            items=[self._out(r) for r in rows[:limit]], next_cursor=_next(rows, limit)
        )

    async def get_mine(self, user_id: uuid.UUID, prescription_id: uuid.UUID) -> PrescriptionDetail:
        row = await self.repo.get(prescription_id)
        if row is None or row.user_id != user_id:
            raise PrescriptionNotFound
        return PrescriptionDetail(**await self._detail(row))

    # ------------------------------------------------------------------ the pharmacist
    async def queue(
        self, status: str, cursor: str | None, limit: int
    ) -> CursorPage[StaffPrescriptionRow]:
        rows = await self.repo.queue(status, _after(cursor), limit + 1)
        items = []
        for row in rows[:limit]:
            user = await self.users.get_user(row.user_id)
            items.append(
                StaffPrescriptionRow(
                    **self._out(row).model_dump(),
                    customer_name=user.name if user else "",
                    customer_phone=user.phone if user else None,
                )
            )
        return CursorPage(items=items, next_cursor=_next(rows, limit))

    async def staff_get(self, prescription_id: uuid.UUID, staff: Staff) -> StaffPrescriptionDetail:
        """Opening a prescription is written to the audit log: it is health information."""
        row = await self._require(prescription_id)
        await self._audit(staff, "prescription.view", row, {})
        return await self._staff_detail(row)

    async def approve(
        self, prescription_id: uuid.UUID, data: ApproveIn, staff: Staff
    ) -> StaffPrescriptionDetail:
        now = today()
        if not now < data.expires_on <= now + timedelta(days=365):
            raise InvalidExpiry
        if data.issued_on and data.issued_on > now:
            raise InvalidExpiry
        row = await self._pending(prescription_id)
        row.status, row.expires_on = "approved", data.expires_on
        row.doctor_name, row.issued_on = data.doctor_name, data.issued_on
        row.allowed_product_ids = (
            [str(i) for i in data.allowed_product_ids] if data.allowed_product_ids else None
        )
        await self._decided(row, staff, None)
        await self._tell(
            row,
            f"{get_company().name}: your prescription is approved until {data.expires_on:%d %b %Y}. "
            f"You can order your medicine now: {get_settings().site_link('/cart')}",
        )
        return await self._staff_detail(row)

    async def reject(
        self, prescription_id: uuid.UUID, reason: str, staff: Staff
    ) -> StaffPrescriptionDetail:
        row = await self._pending(prescription_id)
        row.status, row.rejection_reason = "rejected", reason
        await self._decided(row, staff, reason)
        await self._tell(
            row,
            f"{get_company().name}: we could not approve your prescription: {reason[:120]} Send a new one: "
            f"{get_settings().site_link('/medicine#prescription')}",
        )
        return await self._staff_detail(row)

    # ------------------------------------------------------------------ the daily job
    async def expire_and_clean(self) -> dict[str, int]:
        """Mark approvals that ran out, and remove files 2 years after they ended."""
        now = today()
        expired = await self.repo.ran_out(now)
        for row in expired:
            row.status = "expired"
            await self.repo.add(
                PrescriptionReview(
                    prescription_id=row.id, decision="expired", expires_on=row.expires_on
                )
            )
        old = await self.repo.old_files(now - KEEP_FILES, utcnow() - KEEP_FILES)
        storage = get_storage()
        for row in old:
            for key in [row.file_key, *row.extra_keys]:
                await storage.delete(key)
            row.files_deleted_at = utcnow()
        await self.repo.flush()
        return {"expired": len(expired), "files_removed": len(old)}

    # ------------------------------------------------------------------ inside
    async def _require(self, prescription_id: uuid.UUID, *, lock: bool = False) -> Prescription:
        row = await self.repo.get(prescription_id, lock=lock)
        if row is None:
            raise PrescriptionNotFound
        return row

    async def _pending(self, prescription_id: uuid.UUID) -> Prescription:
        row = await self._require(prescription_id, lock=True)
        if row.status != "pending":
            raise AlreadyDecided(row.status)
        return row

    async def _decided(self, row: Prescription, staff: Staff, reason: str | None) -> None:
        row.reviewed_by, row.reviewed_at = staff.user_id, utcnow()
        await self.repo.add(
            PrescriptionReview(
                prescription_id=row.id,
                decision=row.status,
                reviewer_id=staff.user_id,
                reason=reason,
                expires_on=row.expires_on,
            )
        )
        await self._audit(
            staff,
            f"prescription.{row.status}",
            row,
            {
                "expires_on": row.expires_on.isoformat() if row.expires_on else None,
                "reason": reason,
            },
        )

    async def _tell(self, row: Prescription, text: str) -> None:
        user = await self.users.get_user(row.user_id)
        if user is not None and user.phone:
            await events.publish(PRESCRIPTION_DECIDED, {"phone": user.phone, "text": text})

    async def _audit(
        self, staff: Staff, action: str, row: Prescription, after: dict[str, object]
    ) -> None:
        await self.admin.record_audit(
            action=action,
            entity_type="prescription",
            entity_id=str(row.id),
            actor_user_id=staff.user_id,
            actor_role=staff.role,
            after=after,
            ip=staff.ip,
        )

    @staticmethod
    def _out(row: Prescription) -> PrescriptionOut:
        # an approval that ran out reads as expired even before the daily job marks it
        status = row.status
        if status == "approved" and row.expires_on and row.expires_on < today():
            status = "expired"
        return PrescriptionOut(
            id=row.id,
            status=status,
            patient_name=row.patient_name,
            notes=row.notes,
            pages=1 + len(row.extra_keys),
            doctor_name=row.doctor_name,
            issued_on=row.issued_on,
            expires_on=row.expires_on,
            rejection_reason=row.rejection_reason,
            created_at=row.created_at,
            reviewed_at=row.reviewed_at,
        )

    async def _detail(self, row: Prescription) -> dict[str, object]:
        urls = []
        if row.files_deleted_at is None:
            for n, key in enumerate([row.file_key, *row.extra_keys], start=1):
                urls.append(await signed_link(key, f"prescription-page-{n}"))
        return {
            **self._out(row).model_dump(),
            "file_urls": urls,
            "allowed_product_ids": row.allowed_product_ids,
        }

    async def _staff_detail(self, row: Prescription) -> StaffPrescriptionDetail:
        user = await self.users.get_user(row.user_id)
        return StaffPrescriptionDetail.model_validate(
            {
                **await self._detail(row),
                "customer_name": user.name if user else "",
                "customer_phone": user.phone if user else None,
            }
        )
