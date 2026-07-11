"""Base scanner interface."""

from __future__ import annotations

from abc import ABC, abstractmethod

from fragscan.models import RawItem, Source


class BaseScanner(ABC):
    """Abstract scanner for fetching raw items from an information source."""

    def __init__(self, source: Source) -> None:
        self.source = source

    @abstractmethod
    async def scan(self, limit: int = 50) -> list[RawItem]:
        """Return a list of raw items from the source."""

    async def close(self) -> None:  # noqa: B027
        """Optional cleanup."""
        pass
