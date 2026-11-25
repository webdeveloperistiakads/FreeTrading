"""Roles: customer, seller_owner, seller_staff, pharmacist, support, admin.

Phase: 2
"""

from enum import StrEnum


class Role(StrEnum):
    CUSTOMER = "customer"
    SELLER_OWNER = "seller_owner"
    SELLER_STAFF = "seller_staff"
    PHARMACIST = "pharmacist"
    SUPPORT = "support"
    ADMIN = "admin"
