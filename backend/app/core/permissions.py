"""Roles: customer, seller_owner, seller_staff, pharmacist, support, operations, finance, admin.
Staff permissions are worked out in app/core/staff_permissions.py.

Phase: 2
"""

from enum import StrEnum


class Role(StrEnum):
    CUSTOMER = "customer"
    SELLER_OWNER = "seller_owner"
    SELLER_STAFF = "seller_staff"
    PHARMACIST = "pharmacist"
    SUPPORT = "support"
    OPERATIONS = "operations"
    FINANCE = "finance"
    ADMIN = "admin"
