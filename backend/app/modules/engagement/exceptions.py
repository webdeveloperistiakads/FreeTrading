"""Errors raised by engagement.

Phase: 7
"""

from app.core.errors import AppError


class EngagementError(AppError):
    """Base error for the engagement module."""


class NotAVerifiedBuyer(EngagementError):
    def __init__(self) -> None:
        super().__init__(
            "not_a_verified_buyer",
            "You can review a product after an order with it was delivered to you.",
            403,
        )


class AlreadyReviewed(EngagementError):
    def __init__(self) -> None:
        super().__init__("already_reviewed", "You already reviewed this purchase.", 409)


class ReviewNotFound(EngagementError):
    def __init__(self) -> None:
        super().__init__("review_not_found", "That review does not exist.", 404)


class OwnReview(EngagementError):
    def __init__(self) -> None:
        super().__init__("own_review", "You cannot vote for your own review.", 409)


class AlreadyReplied(EngagementError):
    def __init__(self) -> None:
        super().__init__("already_replied", "This review already has your reply.", 409)


class QuestionNotFound(EngagementError):
    def __init__(self) -> None:
        super().__init__("question_not_found", "That question does not exist.", 404)


class AlreadyAnswered(EngagementError):
    def __init__(self) -> None:
        super().__init__("already_answered", "This question is already answered.", 409)


class WishlistFull(EngagementError):
    def __init__(self, most: int) -> None:
        super().__init__("wishlist_full", f"A wishlist holds at most {most} products.", 409)
