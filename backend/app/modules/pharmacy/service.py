"""Business rules for pharmacy; the only place other modules may call.

Phase: 4 (the checkout question), later (upload and pharmacist review)
"""

import uuid


class PharmacyService:
    """The only file other modules may import from this module."""

    async def approved_prescriptions(
        self, user_id: uuid.UUID, product_ids: list[uuid.UUID]
    ) -> dict[uuid.UUID, uuid.UUID]:
        """{product_id: prescription_id} for medicines this person may buy now.

        Prescription upload and pharmacist approval are not built yet, so nothing is approved and
        checkout refuses every prescription medicine.
        """
        return {}
