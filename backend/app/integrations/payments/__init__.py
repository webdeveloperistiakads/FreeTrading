"""Online payment companies and the provider factory.

Phase: 10

Cash on delivery is not here: there is nobody to call. ONLINE_PAYMENTS_ENABLED=false (the default)
means no online method exists at all.
"""

from app.core.config import get_settings
from app.integrations.payments.base import PaymentError, PaymentProvider
from app.integrations.payments.bkash import BkashProvider
from app.integrations.payments.fake import FakePaymentProvider
from app.integrations.payments.nagad import NagadProvider

ONLINE_METHODS = ("bkash", "nagad")

_override: PaymentProvider | None = None


def set_payment_provider(provider: PaymentProvider | None) -> None:
    """For tests: use this provider for every method."""
    global _override
    _override = provider


def configured_methods() -> list[str]:
    """The methods that could take money with today's settings, whether switched on or not."""
    s = get_settings()
    if s.PAYMENT_PROVIDER == "fake":
        return list(ONLINE_METHODS)
    ready = {"bkash": s.bkash_ready, "nagad": s.nagad_ready}
    return [method for method in ONLINE_METHODS if ready[method]]


def available_methods() -> list[str]:
    """What customers may choose besides cash on delivery. Empty while the switch is off."""
    return configured_methods() if get_settings().ONLINE_PAYMENTS_ENABLED else []


def get_payment_provider(method: str) -> PaymentProvider:
    """The provider behind a method. Used for payments that already exist too, so it works even
    after the switch was turned off again."""
    if _override is not None:
        return _override
    if method not in ONLINE_METHODS:
        raise PaymentError(f"{method} is not an online payment method.")
    if get_settings().PAYMENT_PROVIDER == "fake":
        return FakePaymentProvider()
    return BkashProvider() if method == "bkash" else NagadProvider()
