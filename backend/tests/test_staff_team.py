"""Admin phase 2: the team, invites, the owner's actions and the ownership transfer.

Phase: admin 2
"""

import re
import uuid
from typing import Any

import httpx
import pytest
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.core.password_rules import common_passwords
from app.core.permissions import Role
from app.integrations.sms.fake import FakeSmsProvider
from app.modules.admin import team_service
from app.modules.admin.staff_dependencies import build_team_service
from tests.factories.front_door import go_live, names
from tests.factories.staff_flow import (
    REASON,
    A,
    Clock,
    Person,
    S,
    at,
    code,
    csrf,
    outcome,
    password_step,
    person,
    scalar,
    sign_in,
    step_up,
    wrong_code,
)

GOOD = "plum-harbour-kettle-92"
__all__ = ["at"]


class Mail:
    def __init__(self) -> None:
        self.sent: list[tuple[str, str]] = []

    async def send(self, to: str, subject: str, html: str, text: str) -> None:
        self.sent.append((to, text))


@pytest.fixture
def mail(monkeypatch: pytest.MonkeyPatch) -> Mail:
    box = Mail()
    monkeypatch.setattr(team_service, "get_email_provider", lambda: box)
    monkeypatch.setattr(get_settings(), "ENV", "development")
    return box


async def boss(
    new_client: Any, session: AsyncSession, at: Clock
) -> tuple[Person, httpx.AsyncClient]:
    """The owner, signed in and freshly confirmed."""
    owner = await person(session, Role.ADMIN, owner=True)
    http = await sign_in(new_client, owner, at)
    await step_up(http, owner, at)
    return owner, http


def new_staff(**changes: Any) -> dict[str, Any]:
    n = uuid.uuid4().int % 10**8
    return {
        "name": "Rahima Khatun",
        "email": f"rahima.{n}@example.com",
        "phone": f"+88017{n:08d}",
        "role": "support",
        **changes,
    }


async def invite(owner: httpx.AsyncClient, **changes: Any) -> tuple[dict[str, Any], str]:
    r = await owner.post(f"{A}/team", json=new_staff(**changes))
    assert r.status_code == 201, r.text
    body = r.json()
    return body["member"], body["invite_link"].split("#token=")[1]


async def works(http: httpx.AsyncClient, token: str) -> bool:
    r = await http.get(f"{S}/invite/check", headers={"X-Invite-Token": token})
    assert r.status_code == 200 and set(r.json()) == {"valid"}, r.text  # nothing about anybody
    return bool(r.json()["valid"])


async def accept(
    http: httpx.AsyncClient, token: str, password: str = GOOD, digits: str | None = None
) -> httpx.Response:
    body = {"token": token, "password": password, **({"code": digits} if digits else {})}
    r = await http.post(f"{S}/invite/accept", json=body)
    if r.status_code == 200 and r.json()["complete"]:
        csrf(http)
    return r


async def row_id(session: AsyncSession, who: Person) -> str:
    return str(await scalar(session, "SELECT id FROM staff_members WHERE user_id = :u", u=who.id))


async def audited(session: AsyncSession, action: str, user_id: Any) -> int:
    return int(
        await scalar(
            session,
            "SELECT count(*) FROM audit_logs WHERE action = :a AND entity_id = :u AND reason = :r",
            a=action,
            u=str(user_id),
            r=REASON,
        )
    )


# ------------------------------------------------------------------ creating and inviting
async def test_an_invite_makes_a_full_account(
    new_client: Any, db_session: AsyncSession, at: Clock, mail: Mail
) -> None:
    _, owner = await boss(new_client, db_session, at)
    data = new_staff()
    r = await owner.post(f"{A}/team", json=data)
    assert r.status_code == 201, r.text
    member, link = r.json()["member"], r.json()["invite_link"]
    token = link.split("#token=")[1]
    assert (member["status"], member["two_factor"], member["role"]) == ("invited", False, "support")
    assert data["phone"] not in r.text and member["phone_masked"]
    assert len(token) >= 43  # 32 random bytes
    assert mail.sent[0][0] == data["email"] and link in mail.sent[0][1]
    kept = await scalar(db_session, "SELECT token_hash FROM staff_invites")
    assert token not in kept
    password = await scalar(
        db_session, "SELECT password_hash FROM users WHERE id = :u", u=member["user_id"]
    )
    assert password is None  # the owner never sets one

    guest: httpx.AsyncClient = new_client()
    # invited people can do nothing yet
    assert outcome(await password_step(guest, data["email"], GOOD)) == (401, "sign_in_failed")
    assert await works(guest, token) and not await works(guest, "x" * 43)
    first = (await accept(guest, token)).json()
    assert first["complete"] is False and first["recovery_codes"] is None
    secret = first["setup"]["secret"]
    assert await works(guest, token)  # not used up before the end
    assert outcome(await accept(guest, token, digits=wrong_code(secret))) == (401, "wrong_code")
    assert outcome(await guest.get(f"{A}/me")) == (404, "not_found")
    done = (await accept(guest, token, digits=code(secret))).json()
    assert done["complete"] and len(done["recovery_codes"]) == 10
    me = (await guest.get(f"{A}/me")).json()
    assert (me["role"], me["status"], me["two_factor"]) == ("support", "active", True)
    # single use
    assert not await works(guest, token)
    assert outcome(await accept(new_client(), token)) == (400, "invite_invalid")
    detail = (await owner.get(f"{A}/team/{member['id']}")).json()
    assert detail["status"] == "active" and len(detail["sessions"]) == 1
    assert "staff.invite_accepted" in {a["action"] for a in detail["activity"]}


async def test_an_invite_ends_after_a_day_and_a_new_one_kills_the_old(
    new_client: Any, db_session: AsyncSession, at: Clock, mail: Mail
) -> None:
    who, owner = await boss(new_client, db_session, at)
    member, first = await invite(owner)
    guest: httpx.AsyncClient = new_client()
    at.advance(hours=23, minutes=59)
    assert await works(guest, first)
    at.advance(minutes=2)
    assert not await works(guest, first)
    assert outcome(await accept(guest, first)) == (400, "invite_invalid")

    owner = await sign_in(new_client, who, at)
    await step_up(owner, who, at)
    url = f"{A}/team/{member['id']}/resend-invite"
    second = (await owner.post(url, json={"reason": REASON})).json()["invite_link"].split("=")[1]
    third = (await owner.post(url, json={"reason": REASON})).json()["invite_link"].split("=")[1]
    assert len({first, second, third}) == 3
    assert not await works(guest, second) and await works(guest, third)
    assert await audited(db_session, "staff.invite_resent", member["user_id"]) == 2


@pytest.mark.parametrize(
    "bad",
    [
        "short-one-1",
        "password1234",
        "qwertyuiop123",
        "aaaaaaaaaaaaaaaa",
        "Rahima Khatun",
        "RAHIMAKHATUN",
    ],
)
async def test_a_weak_password_is_refused(
    new_client: Any, db_session: AsyncSession, at: Clock, mail: Mail, bad: str
) -> None:
    _, owner = await boss(new_client, db_session, at)
    _, token = await invite(owner)
    guest: httpx.AsyncClient = new_client()
    r = await accept(guest, token, bad)
    assert outcome(r) == (422, "weak_password"), bad
    assert await works(guest, token)


async def test_the_email_is_no_password_and_an_old_password_is_not_taken_again(
    new_client: Any, db_session: AsyncSession, at: Clock, mail: Mail
) -> None:
    assert len(common_passwords()) >= 10_000
    who, owner = await boss(new_client, db_session, at)
    data = new_staff()
    member, token = await invite(owner, **data)
    guest: httpx.AsyncClient = new_client()
    assert outcome(await accept(guest, token, data["email"].upper())) == (422, "weak_password")
    secret = (await accept(guest, token)).json()["setup"]["secret"]
    assert (await accept(guest, token, digits=code(secret))).json()["complete"]
    # disabled before ever... a new invite for an account that has had a password
    await scalar(
        db_session,
        "UPDATE staff_members SET status = 'invited' WHERE id = :i RETURNING 1",
        i=member["id"],
    )
    db_session.expire_all()
    r = await owner.post(f"{A}/team/{member['id']}/resend-invite", json={"reason": REASON})
    again = r.json()["invite_link"].split("=")[1]
    assert outcome(await accept(new_client(), again, GOOD)) == (422, "weak_password")


async def test_wrong_codes_on_an_invite_lock_it(
    new_client: Any, db_session: AsyncSession, at: Clock, mail: Mail
) -> None:
    _, owner = await boss(new_client, db_session, at)
    _, token = await invite(owner)
    guest: httpx.AsyncClient = new_client()
    secret = (await accept(guest, token)).json()["setup"]["secret"]
    seen = [outcome(await accept(guest, token, digits=wrong_code(secret))) for _ in range(5)]
    assert seen == [(401, "wrong_code")] * 4 + [(400, "invite_invalid")]
    assert outcome(await accept(guest, token, digits=code(secret))) == (400, "invite_invalid")


async def test_what_may_not_be_created(
    new_client: Any, db_session: AsyncSession, at: Clock, mail: Mail
) -> None:
    who, owner = await boss(new_client, db_session, at)
    taken = await person(db_session)
    for changes, wanted in (
        ({"role": "owner"}, (422, "owner_role")),
        ({"role": "emperor"}, (422, "unknown_role")),
        ({"overrides": {"team": "view"}}, (409, "not_for_this_role")),
        ({"overrides": {"access": "approve"}, "role": "co_admin"}, (409, "not_for_this_role")),
        ({"overrides": {"nothing": "view"}}, (422, "unknown_permission")),
        ({"email": taken.email.upper()}, (409, "email_taken")),
        ({"phone": taken.phone}, (409, "phone_taken")),
        ({"phone": "+14155550100"}, (422, "validation_error")),
        ({"password": GOOD}, (422, "validation_error")),
    ):
        r = await owner.post(f"{A}/team", json=new_staff(**changes))
        assert outcome(r) == wanted, f"{changes}: {r.text}"
    assert mail.sent == []


async def test_production_never_shows_the_link_and_needs_a_real_email_provider(
    new_client: Any,
    db_session: AsyncSession,
    at: Clock,
    mail: Mail,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    _, owner = await boss(new_client, db_session, at)
    await go_live(db_session, monkeypatch, "production")
    monkeypatch.setattr(get_settings(), "EMAIL_PROVIDER", "fake")
    r = await owner.post(f"{A}/team", json=new_staff())
    assert outcome(r) == (503, "email_not_configured") and mail.sent == []
    monkeypatch.setattr(get_settings(), "EMAIL_PROVIDER", "ses")
    r = await owner.post(f"{A}/team", json=new_staff())
    assert r.status_code == 201 and r.json()["invite_link"] is None
    row = await names(db_session)
    assert f"/{row.admin_path}#invite=" in mail.sent[0][1]  # at the private address
    assert (await owner.get(f"{S}/invite/page")).status_code == 404


# ------------------------------------------------------------------ only the owner
def team_calls(staff_id: str) -> list[tuple[str, str, dict[str, Any]]]:
    one = f"{A}/team/{staff_id}"
    why = {"reason": REASON}
    typed = {**why, "confirm": "x@example.com"}
    return [
        ("GET", f"{A}/team", {}),
        ("GET", one, {}),
        ("POST", f"{A}/team", new_staff()),
        ("POST", f"{one}/disable", typed),
        ("POST", f"{one}/enable", why),
        ("POST", f"{one}/delete", typed),
        ("POST", f"{one}/reset-2fa", why),
        ("POST", f"{one}/sign-out", why),
        ("POST", f"{one}/role", {**why, "role": "finance"}),
        ("POST", f"{one}/resend-invite", why),
        ("POST", f"{A}/team/transfer/start", why),
        ("POST", f"{A}/team/transfer/confirm", {**why, "email": "x@example.com", "code": "1"}),
    ]


async def test_a_co_admin_gets_403_even_with_the_permission_in_the_data(
    new_client: Any, db_session: AsyncSession, at: Clock, mail: Mail
) -> None:
    owner = await person(db_session, Role.ADMIN, owner=True)
    co = await person(db_session, Role.ADMIN)
    for key in ("team", "access"):
        await scalar(
            db_session,
            "INSERT INTO staff_permission_overrides (id, staff_id, permission_key, level) "
            "VALUES (gen_random_uuid(), :s, :k, 'approve') RETURNING 1",
            s=await row_id(db_session, co),
            k=key,
        )
    http = await sign_in(new_client, co, at)
    await step_up(http, co, at)
    target = await row_id(db_session, owner)
    for method, url, body in team_calls(target):
        r = await http.request(method, url, json=body or None)
        assert r.status_code == 403, f"{method} {url}: {r.text}"
    # and the service refuses on its own, whatever the router thinks
    service = build_team_service(db_session)
    staff = team_service.Staff(user_id=co.id, role="admin")
    with pytest.raises(team_service.OwnerOnly):
        await service.sign_out(staff, uuid.UUID(target), REASON)
    assert await scalar(db_session, "SELECT role FROM staff_members WHERE id = :i", i=target) == (
        "owner"
    )


async def test_nobody_acts_on_themselves_and_the_owner_stays(
    new_client: Any, db_session: AsyncSession, at: Clock, mail: Mail
) -> None:
    owner, http = await boss(new_client, db_session, at)
    mine = await row_id(db_session, owner)
    for method, url, body in team_calls(mine):
        if mine not in url or method != "POST":
            continue
        if "confirm" in body:
            body = {**body, "confirm": owner.email}
        r = await http.request(method, url, json=body)
        assert outcome(r) == (409, "self_action"), f"{url}: {r.text}"
    # the other doors to the same account are shut too
    co = await person(db_session, Role.ADMIN)
    other = await sign_in(new_client, co, at)
    await step_up(other, co, at)
    for url, body in (
        (f"{A}/users/{owner.id}/block", None),
        (f"{A}/users/{owner.id}/reset-sessions", None),
    ):
        r = await other.post(url, json=body)
        assert r.status_code in (403, 409), f"{url}: {r.text}"
    r = await other.put(f"{A}/users/{owner.id}/roles", json={"roles": ["support"]})
    assert r.status_code in (403, 409), r.text
    assert (await http.get(f"{A}/me")).json()["owner"] is True


# ------------------------------------------------------------------ the owner's actions
async def test_each_action_needs_a_reason_and_the_typed_email(
    new_client: Any, db_session: AsyncSession, at: Clock, mail: Mail
) -> None:
    _, owner = await boss(new_client, db_session, at)
    who = await person(db_session)
    one = f"{A}/team/{await row_id(db_session, who)}"
    for name in ("disable", "enable", "delete", "reset-2fa", "sign-out", "role", "resend-invite"):
        for bad in ({}, {"reason": "no"}, {"reason": "x" * 301}):
            r = await owner.post(f"{one}/{name}", json=bad)
            assert r.status_code == 422, f"{name} {bad}: {r.text}"
    for name in ("disable", "delete"):
        assert (await owner.post(f"{one}/{name}", json={"reason": REASON})).status_code == 422
        r = await owner.post(
            f"{one}/{name}", json={"reason": REASON, "confirm": "somebody@example.com"}
        )
        assert outcome(r) == (422, "confirmation_wrong"), r.text
    assert await scalar(db_session, "SELECT count(*) FROM audit_logs WHERE reason IS NOT NULL") == 0


async def test_disable_and_enable(
    new_client: Any, db_session: AsyncSession, at: Clock, mail: Mail
) -> None:
    _, owner = await boss(new_client, db_session, at)
    who = await person(db_session)
    theirs = await sign_in(new_client, who, at)
    one = f"{A}/team/{await row_id(db_session, who)}"
    body = {"reason": REASON, "confirm": f"  {who.email.upper()} "}
    r = await owner.post(f"{one}/disable", json=body)
    assert r.status_code == 200 and r.json()["status"] == "disabled", r.text
    assert (await theirs.get(f"{A}/me")).status_code == 404  # on the very next request
    refused = await password_step(new_client(), who.email)
    assert outcome(refused) == (401, "sign_in_failed")
    assert outcome(await owner.post(f"{one}/disable", json=body)) == (409, "wrong_status")
    r = await owner.post(f"{one}/enable", json={"reason": REASON})
    assert r.json()["status"] == "active"
    assert (await theirs.get(f"{A}/me")).status_code == 404  # old sessions stay dead
    await sign_in(new_client, who, at)
    for action in ("staff.disable", "staff.enable"):
        assert await audited(db_session, action, who.id) == 1, action
    changed = await scalar(
        db_session, "SELECT before->>'status' FROM audit_logs WHERE action = 'staff.disable'"
    )
    assert changed == "active"


async def test_delete_keeps_the_name_and_holds_email_and_phone_for_90_days(
    new_client: Any, db_session: AsyncSession, at: Clock, mail: Mail
) -> None:
    boss_, owner = await boss(new_client, db_session, at)
    who = await person(db_session)
    theirs = await sign_in(new_client, who, at)
    staff_id = await row_id(db_session, who)
    r = await owner.post(
        f"{A}/team/{staff_id}/delete", json={"reason": REASON, "confirm": who.email}
    )
    assert r.status_code == 200, r.text
    assert (await theirs.get(f"{A}/me")).status_code == 404
    assert outcome(await password_step(new_client(), who.email)) == (401, "sign_in_failed")
    listed = (await owner.get(f"{A}/team?limit=100")).json()["items"]
    assert staff_id not in {m["id"] for m in listed}
    assert (await owner.get(f"{A}/team/{staff_id}")).status_code == 404
    name = await scalar(db_session, "SELECT name FROM users WHERE id = :u", u=who.id)
    assert name == who.name and await audited(db_session, "staff.delete", who.id) == 1

    for days, wanted in ((89, 409), (2, 201)):
        at.advance(days=days)
        owner = await sign_in(new_client, boss_, at)
        await step_up(owner, boss_, at)
        r = await owner.post(f"{A}/team", json=new_staff(email=who.email, phone=who.phone))
        assert r.status_code == wanted, r.text
    assert await scalar(db_session, "SELECT name FROM users WHERE id = :u", u=who.id) == who.name


async def test_reset_two_factor_and_force_sign_out(
    new_client: Any, db_session: AsyncSession, at: Clock, mail: Mail
) -> None:
    _, owner = await boss(new_client, db_session, at)
    who = await person(db_session)
    first = await sign_in(new_client, who, at)
    second = await sign_in(new_client, who, at)
    one = f"{A}/team/{await row_id(db_session, who)}"
    r = await owner.post(f"{one}/sign-out", json={"reason": REASON})
    assert r.json() == {"ended": 2}
    for http in (first, second):
        assert (await http.get(f"{A}/me")).status_code == 404
    third = await sign_in(new_client, who, at)
    r = await owner.post(f"{one}/reset-2fa", json={"reason": REASON})
    assert r.status_code == 200 and r.json()["two_factor"] is False, r.text
    assert (await third.get(f"{A}/me")).status_code == 404
    left = await scalar(
        db_session,
        "SELECT count(*) FROM staff_recovery_codes c JOIN staff_members m ON m.id = c.staff_id "
        "WHERE m.user_id = :u",
        u=who.id,
    )
    assert left == 0
    fresh: httpx.AsyncClient = new_client()
    assert (await password_step(fresh, who.email)).json() == {"next": "enrol"}
    for action in ("staff.force_sign_out", "staff.two_factor_reset"):
        assert await audited(db_session, action, who.id) == 1, action


async def test_changing_the_role(
    new_client: Any, db_session: AsyncSession, at: Clock, mail: Mail
) -> None:
    _, owner = await boss(new_client, db_session, at)
    who = await person(db_session)
    theirs = await sign_in(new_client, who, at)
    one = f"{A}/team/{await row_id(db_session, who)}"
    for role, wanted in (("owner", "owner_role"), ("emperor", "unknown_role")):
        r = await owner.post(f"{one}/role", json={"reason": REASON, "role": role})
        assert outcome(r) == (422, wanted)
    body = {"reason": REASON, "role": "finance", "overrides": {"team": "view"}}
    assert outcome(await owner.post(f"{one}/role", json=body)) == (409, "not_for_this_role")
    body["overrides"] = {"orders": "view"}
    r = await owner.post(f"{one}/role", json=body)
    assert r.status_code == 200 and r.json()["role"] == "finance", r.text
    assert (await theirs.get(f"{A}/me")).status_code == 404  # new rights, new sign in
    me = (await (await sign_in(new_client, who, at)).get(f"{A}/me")).json()
    assert me["role"] == "finance" and me["permissions"]["orders"] == "view"
    assert await audited(db_session, "staff.role", who.id) == 1
    both = await scalar(
        db_session,
        "SELECT (before->>'role') || '>' || (after->>'role') FROM audit_logs "
        "WHERE action = 'staff.role'",
    )
    assert both == "support>finance"


async def test_the_list_filters_and_pages(
    new_client: Any, db_session: AsyncSession, at: Clock, mail: Mail
) -> None:
    _, owner = await boss(new_client, db_session, at)
    for name, role in (("Karim Uddin", "support"), ("Nasrin Akter", "finance")):
        await invite(owner, name=name, role=role)

    async def names(query: str) -> list[str]:
        r = await owner.get(f"{A}/team?{query}")
        assert r.status_code == 200, r.text
        return [m["name"] for m in r.json()["items"]]

    assert await names("search=karim") == ["Karim Uddin"]
    assert await names("role=finance") == ["Nasrin Akter"]
    assert sorted(await names("status=invited")) == ["Karim Uddin", "Nasrin Akter"]
    assert len(await names("status=active")) == 1
    seen: list[str] = []
    cursor = ""
    while True:
        page = (await owner.get(f"{A}/team?limit=1{cursor}")).json()
        seen += [m["id"] for m in page["items"]]
        if not page["next_cursor"]:
            break
        cursor = f"&cursor={page['next_cursor']}"
    assert len(seen) == len(set(seen)) == 3
    first = (await owner.get(f"{A}/team?status=active")).json()["items"][0]
    assert first["owner"] and first["two_factor"] and first["last_sign_in"]["ip_area"]


# ------------------------------------------------------------------ handing over
async def test_the_ownership_is_handed_over(
    new_client: Any, db_session: AsyncSession, at: Clock, mail: Mail
) -> None:
    owner, http = await boss(new_client, db_session, at)
    heir = await person(db_session, Role.SUPPORT)
    theirs = await sign_in(new_client, heir, at)
    FakeSmsProvider.outbox.clear()
    confirm = f"{A}/team/transfer/confirm"
    body = {"reason": REASON, "email": heir.email, "code": "000000"}
    assert outcome(await http.post(confirm, json=body)) == (409, "wrong_status")  # not asked
    r = await http.post(f"{A}/team/transfer/start", json={"reason": REASON})
    assert r.status_code == 200, r.text
    to, message = FakeSmsProvider.outbox[-1][:2]
    assert to == owner.phone
    sent = re.search(r"\b\d{6}\b", message)
    assert sent
    wrong = "000000" if sent[0] != "000000" else "111111"
    assert outcome(await http.post(confirm, json={**body, "code": wrong})) == (401, "wrong_code")
    body["code"] = sent[0]
    stranger = {**body, "email": "nobody@example.com"}
    assert (await http.post(confirm, json=stranger)).status_code == 404
    assert outcome(await http.post(confirm, json={**body, "email": owner.email})) == (
        409,
        "self_action",
    )
    r = await http.post(confirm, json=body)
    assert r.status_code == 200 and r.json()["role"] == "owner", r.text
    for client in (http, theirs):
        assert (await client.get(f"{A}/me")).status_code == 404
    roles = dict(
        (
            await db_session.execute(
                text("SELECT user_id, role FROM staff_members WHERE user_id IN (:a, :b)"),
                {"a": owner.id, "b": heir.id},
            )
        ).all()
    )
    assert roles == {owner.id: "co_admin", heir.id: "owner"}
    assert await scalar(db_session, "SELECT count(*) FROM staff_members WHERE role='owner'") == 1
    old = (await (await sign_in(new_client, owner, at)).get(f"{A}/me")).json()
    assert old["role"] == "co_admin" and "team" not in old["permissions"]
    assert await audited(db_session, "staff.ownership_received", heir.id) == 1
    assert await audited(db_session, "staff.ownership_given", owner.id) == 1


async def test_a_transfer_code_ends_and_cannot_be_guessed(
    new_client: Any, db_session: AsyncSession, at: Clock, mail: Mail
) -> None:
    owner, http = await boss(new_client, db_session, at)
    heir = await person(db_session)
    start, confirm = f"{A}/team/transfer/start", f"{A}/team/transfer/confirm"

    async def ask() -> dict[str, str]:
        FakeSmsProvider.outbox.clear()
        assert (await http.post(start, json={"reason": REASON})).status_code == 200
        found = re.search(r"\b\d{6}\b", FakeSmsProvider.outbox[-1][1])
        assert found
        return {"reason": REASON, "email": heir.email, "code": found[0]}

    late = await ask()
    at.advance(minutes=11)
    await step_up(http, owner, at)
    assert outcome(await http.post(confirm, json=late)) == (409, "wrong_status")
    body = await ask()
    wrong = "000000" if body["code"] != "000000" else "111111"
    for _ in range(team_service.CODE_TRIES):
        r = await http.post(confirm, json={**body, "code": wrong})
        assert outcome(r) == (401, "wrong_code")
    assert outcome(await http.post(confirm, json=body)) == (409, "wrong_status")
    # an invited person cannot be given the ownership
    member, _ = await invite(http)
    body = await ask()
    r = await http.post(confirm, json={**body, "email": member["email"]})
    assert outcome(r) == (409, "wrong_status"), r.text
    assert (await http.get(f"{A}/me")).json()["owner"] is True
