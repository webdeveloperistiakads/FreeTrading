"""Redis rate limits for OTP, login, tracking, checkout.

Phase: 2
"""


async def limit(key: str, max_requests: int, window_seconds: int) -> None:
    """Raise a 429 AppError when the key went over max_requests in the window."""
    raise NotImplementedError("Phase 2")
