"""Payment methods and the provider factory.

Phase: 1
"""

from app.integrations.payments.base import PaymentProvider
from app.integrations.payments.bkash import BkashPayment
from app.integrations.payments.cod import CodPayment
from app.integrations.payments.nagad import NagadPayment


def get_payment_provider(method: str = "cod") -> PaymentProvider:
    """Pick a payment provider by method name (cod, bkash, nagad)."""
    if method == "bkash":
        return BkashPayment()
    if method == "nagad":
        return NagadPayment()
    return CodPayment()
