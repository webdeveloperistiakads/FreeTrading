"""Staff roles, permission keys and the admin navigation. Pure rules: nothing here reads the database.

Phase: admin 1

The defaults are the "Screen list" board of docs/design/freya-admin-panel-design.html. Levels:
view < edit < approve (a higher level includes the lower ones).
"""

from collections.abc import Iterable, Mapping
from enum import IntEnum, StrEnum

from app.core.permissions import Role


class StaffRole(StrEnum):
    OWNER = "owner"
    CO_ADMIN = "co_admin"
    OPERATIONS = "operations"
    FINANCE = "finance"
    SUPPORT = "support"
    PHARMACIST = "pharmacist"


class Level(IntEnum):
    VIEW = 1
    EDIT = 2
    APPROVE = 3

    @property
    def word(self) -> str:
        return self.name.lower()

    @classmethod
    def of(cls, word: str) -> "Level":
        return cls[word.upper()]


NONE = "none"  # an override that takes a permission away

# permission key -> navigation group
GROUPS: dict[str, tuple[str, ...]] = {
    "sales": ("orders", "returns", "customers", "reviews"),
    "catalogue": ("catalogue",),
    "sellers": ("sellers", "payouts"),
    "pharmacy": ("pharmacy",),
    "growth": ("growth",),
    "operations": ("shipping", "cod", "payments", "support"),
    "overview": ("reports",),
    "system": ("health", "sms", "team", "access", "settings", "audit"),
}
KEYS: tuple[str, ...] = tuple(key for keys in GROUPS.values() for key in keys)

OWNER_ONLY = frozenset({"team", "access"})
# the owner may give these to a co-admin, and to nobody else
OWNER_GIVES_CO_ADMIN = frozenset({"settings", "audit"})


def _at(level: Level, *keys: str) -> dict[str, Level]:
    return dict.fromkeys(keys, level)


_EVERYTHING = _at(Level.APPROVE, *KEYS)

DEFAULTS: dict[StaffRole, dict[str, Level]] = {
    StaffRole.OWNER: _EVERYTHING,
    StaffRole.CO_ADMIN: {
        k: v for k, v in _EVERYTHING.items() if k not in OWNER_ONLY | OWNER_GIVES_CO_ADMIN
    },
    StaffRole.OPERATIONS: {
        **_at(
            Level.APPROVE,
            "orders",
            "returns",
            "customers",
            "reviews",
            "catalogue",
            "sellers",
            "growth",
            "shipping",
            "payments",
            "support",
        ),
        "sms": Level.EDIT,
        **_at(Level.VIEW, "reports", "health"),
    },
    StaffRole.FINANCE: {**_at(Level.APPROVE, "payouts", "cod"), "reports": Level.VIEW},
    # support looks at orders and customers and works the tickets; it changes no order or account
    StaffRole.SUPPORT: {**_at(Level.VIEW, "orders", "customers"), "support": Level.APPROVE},
    StaffRole.PHARMACIST: {"pharmacy": Level.APPROVE},
}

# The old role column (user_roles) keeps working: what a staff role is called there. The order is
# the order of preference when one person holds several.
LEGACY_OF: dict[StaffRole, Role] = {
    StaffRole.OWNER: Role.ADMIN,
    StaffRole.CO_ADMIN: Role.ADMIN,
    StaffRole.OPERATIONS: Role.OPERATIONS,
    StaffRole.FINANCE: Role.FINANCE,
    StaffRole.SUPPORT: Role.SUPPORT,
    StaffRole.PHARMACIST: Role.PHARMACIST,
}
FROM_LEGACY: dict[Role, StaffRole] = {
    Role.ADMIN: StaffRole.CO_ADMIN,  # an owner is only ever named in the staff table
    Role.OPERATIONS: StaffRole.OPERATIONS,
    Role.FINANCE: StaffRole.FINANCE,
    Role.SUPPORT: StaffRole.SUPPORT,
    Role.PHARMACIST: StaffRole.PHARMACIST,
}
STAFF_LEGACY: tuple[Role, ...] = tuple(FROM_LEGACY)


def never_allowed(role: StaffRole, key: str) -> bool:
    if role is StaffRole.OWNER:
        return False
    if key in OWNER_ONLY:
        return True
    return key in OWNER_GIVES_CO_ADMIN and role is not StaffRole.CO_ADMIN


def effective_permissions(
    role: StaffRole,
    overrides: Mapping[str, str] | None = None,
    also: Iterable[StaffRole] = (),
) -> dict[str, Level]:
    """The defaults of the role (and of any further role the same person holds), then the
    person's own extras and removals, without anything the role can never have."""
    found = dict(DEFAULTS[role])
    for other in also:
        for key, level in DEFAULTS[other].items():
            found[key] = max(level, found.get(key, level))
    if role is not StaffRole.OWNER:  # nothing can be taken from or added to the owner
        for key, word in (overrides or {}).items():
            if key not in KEYS:
                continue
            if word == NONE:
                found.pop(key, None)
            else:
                found[key] = Level.of(word)
    return {k: found[k] for k in KEYS if k in found and not never_allowed(role, k)}


# The navigation of the design, in its order: (group, id, label, permission keys all needed)
NAVIGATION: tuple[tuple[str, str, str, tuple[str, ...]], ...] = (
    # no key of its own: the screen shows both sales numbers and orders to act on
    ("Overview", "dashboard", "Dashboard", ("reports", "orders")),
    ("Overview", "reports", "Reports", ("reports",)),
    ("Sales", "orders", "Orders", ("orders",)),
    ("Sales", "returns", "Returns and refunds", ("returns",)),
    ("Sales", "customers", "Customers", ("customers",)),
    ("Sales", "reviews", "Reviews and Q and A", ("reviews",)),
    ("Catalogue", "review", "Products to review", ("catalogue",)),
    ("Catalogue", "products", "Products", ("catalogue",)),
    ("Catalogue", "categories", "Categories", ("catalogue",)),
    ("Catalogue", "brands", "Brands and attributes", ("catalogue",)),
    ("Catalogue", "inventory", "Inventory", ("catalogue",)),
    ("Sellers", "applications", "Seller applications", ("sellers",)),
    ("Sellers", "sellers", "Sellers", ("sellers",)),
    ("Sellers", "payouts", "Payouts", ("payouts",)),
    # the design gives statements to the owner and co-admins only: shop and money together
    ("Sellers", "statements", "Seller statements", ("sellers", "payouts")),
    ("Pharmacy", "rx", "Prescriptions", ("pharmacy",)),
    ("Growth", "landing", "Landing pages", ("growth",)),
    ("Growth", "vouchers", "Vouchers and flash sales", ("growth",)),
    ("Growth", "banners", "Banners and homepage", ("growth",)),
    ("Growth", "seo", "Pages and SEO", ("growth",)),
    ("Operations", "shipping", "Shipping and couriers", ("shipping",)),
    ("Operations", "cod", "COD reconciliation", ("cod",)),
    ("Operations", "payments", "Payment problems", ("payments",)),
    ("Operations", "support", "Support tickets", ("support",)),
    ("System", "team", "Team and co-admins", ("team",)),
    ("System", "security", "Access and security", ("access",)),
    ("System", "sms", "SMS log", ("sms",)),
    ("System", "settings", "Settings", ("settings",)),
    ("System", "audit", "Audit log", ("audit",)),
    ("System", "health", "System health", ("health",)),
)


def navigation(permissions: Mapping[str, Level]) -> list[tuple[str, str, str]]:
    return [
        (group, item, label)
        for group, item, label, needed in NAVIGATION
        if all(key in permissions for key in needed)
    ]
