"""Errors raised by payments.

Phase: 4
"""

from app.core.errors import AppError


class PaymentsError(AppError):
    """Base error for the payments module."""


class PaymentMethodUnavailable(PaymentsError):
    def __init__(self) -> None:
        super().__init__("payment_method_unavailable", "This way of paying is not available.", 404)


class PaymentNotPossible(PaymentsError):
    def __init__(self, message: str = "This order cannot be paid now.") -> None:
        super().__init__("payment_not_possible", message, 409)


class PaymentStartFailed(PaymentsError):
    def __init__(self) -> None:
        super().__init__(
            "payment_start_failed",
            "We could not reach the payment company. Try again in a moment.",
            502,
        )


class PaymentRefundFailed(PaymentsError):
    def __init__(self, message: str = "The payment company did not send the refund.") -> None:
        super().__init__("payment_refund_failed", message, 502)


class RefundTooMuch(PaymentsError):
    def __init__(self) -> None:
        super().__init__(
            "refund_too_much", "That is more than is left of the customer's payment.", 409
        )


class ProblemNotFound(PaymentsError):
    def __init__(self) -> None:
        super().__init__("payment_problem_not_found", "This problem does not exist.", 404)


class ProblemClosed(PaymentsError):
    def __init__(self, message: str = "This problem is already closed.") -> None:
        super().__init__("payment_problem_closed", message, 409)
