"""EmailProvider interface.

Phase: 4
"""

from abc import ABC, abstractmethod


class EmailProvider(ABC):
    @abstractmethod
    async def send(self, to: str, subject: str, html: str, text: str) -> None:
        """Send one email."""
