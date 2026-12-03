"""Staff roles and permissions against the screen list of the admin design.

Phase: admin 1
"""

import pytest

from app.core.staff_permissions import (
    DEFAULTS,
    KEYS,
    NAVIGATION,
    Level,
    StaffRole,
    effective_permissions,
    navigation,
    never_allowed,
)

OWNER, CO, OPS, FIN, SUP, RX = StaffRole

# docs/design/freya-admin-panel-design.html, "Screen list": screen id -> roles besides the owner
# and a co-admin that open it
SCREENS: dict[str, tuple[StaffRole, ...]] = {
    "dashboard": (OPS,),
    "reports": (OPS, FIN),
    "orders": (OPS, SUP),
    "returns": (OPS,),
    "customers": (OPS, SUP),
    "reviews": (OPS,),
    "review": (OPS,),
    "products": (OPS,),
    "categories": (OPS,),
    "brands": (OPS,),
    "inventory": (OPS,),
    "applications": (OPS,),
    "sellers": (OPS,),
    "payouts": (FIN,),
    "statements": (),
    "rx": (RX,),
    "landing": (OPS,),
    "vouchers": (OPS,),
    "banners": (OPS,),
    "seo": (OPS,),
    "shipping": (OPS,),
    "cod": (FIN,),
    "payments": (OPS,),
    "support": (OPS, SUP),
    "team": (),
    "security": (),
    "sms": (OPS,),
    "settings": (),
    "audit": (),
    "health": (OPS,),
}
NOT_FOR_CO_ADMIN = {"team", "security", "settings", "audit"}


def expected(role: StaffRole) -> set[str]:
    if role is OWNER:
        return set(SCREENS)
    if role is CO:
        return set(SCREENS) - NOT_FOR_CO_ADMIN
    return {screen for screen, roles in SCREENS.items() if role in roles}


@pytest.mark.parametrize("role", list(StaffRole))
def test_every_role_sees_exactly_the_screens_of_the_design(role: StaffRole) -> None:
    seen = [item for _, item, _ in navigation(effective_permissions(role))]
    assert set(seen) == expected(role)
    order = [item for _, item, _, _ in NAVIGATION]
    assert seen == [i for i in order if i in seen]


def test_levels_of_the_defaults() -> None:
    assert effective_permissions(OWNER) == dict.fromkeys(KEYS, Level.APPROVE)
    assert effective_permissions(SUP) == {
        "orders": Level.VIEW,
        "customers": Level.VIEW,
        "support": Level.APPROVE,
    }
    assert effective_permissions(RX) == {"pharmacy": Level.APPROVE}
    assert effective_permissions(FIN) == {
        "payouts": Level.APPROVE,
        "cod": Level.APPROVE,
        "reports": Level.VIEW,
    }
    ops = effective_permissions(OPS)
    assert not {"payouts", "cod", "pharmacy", "team", "access", "settings", "audit"} & set(ops)
    assert set(DEFAULTS) == set(StaffRole)


def test_overrides_add_and_remove() -> None:
    found = effective_permissions(SUP, {"returns": "edit", "customers": "none"})
    assert found["returns"] is Level.EDIT and "customers" not in found
    assert effective_permissions(SUP, {"nonsense": "approve"}) == effective_permissions(SUP)


def test_team_and_access_stay_with_the_owner_alone() -> None:
    everything = dict.fromkeys(KEYS, "approve")
    co = effective_permissions(CO, everything)
    assert "team" not in co and "access" not in co
    assert co["settings"] is Level.APPROVE and co["audit"] is Level.APPROVE
    for role in (OPS, FIN, SUP, RX):
        found = effective_permissions(role, everything)
        assert not {"team", "access", "settings", "audit"} & set(found), role
        assert never_allowed(role, "audit")


def test_nothing_is_taken_from_the_owner() -> None:
    assert effective_permissions(OWNER, dict.fromkeys(KEYS, "none")) == effective_permissions(OWNER)


def test_two_roles_held_by_one_person_add_up() -> None:
    both = effective_permissions(SUP, also=[RX])
    assert both["pharmacy"] is Level.APPROVE and both["orders"] is Level.VIEW
