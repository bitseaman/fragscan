"""Abstract storage interface."""

from __future__ import annotations

from abc import ABC, abstractmethod
from typing import Any

from fragscan.models import Event, Fragment, RawItem, Source, Trend


class BaseStore(ABC):
    """Abstract base class for persistence."""

    @abstractmethod
    def init(self) -> None:
        """Initialize the storage backend."""

    @abstractmethod
    def save_source(self, source: Source) -> None:
        """Save or update a source."""

    @abstractmethod
    def get_sources(self, enabled_only: bool = False) -> list[Source]:
        """Get all sources."""

    @abstractmethod
    def save_trend(self, trend: Trend) -> None:
        """Save or update a trend."""

    @abstractmethod
    def get_trends(self, active_only: bool = True) -> list[Trend]:
        """Get all trends."""

    @abstractmethod
    def get_trend(self, trend_id: str) -> Trend | None:
        """Get a trend by id."""

    @abstractmethod
    def save_raw_item(self, raw_item: RawItem) -> str:
        """Save a raw item and return its id."""

    @abstractmethod
    def get_raw_items(self, source_id: str | None = None, limit: int = 100) -> list[RawItem]:
        """Get raw items, optionally filtered by source."""

    @abstractmethod
    def save_fragment(self, fragment: Fragment) -> str:
        """Save a fragment and return its id."""

    @abstractmethod
    def get_fragments(
        self,
        trend_id: str | None = None,
        domain: str | None = None,
        limit: int = 100,
    ) -> list[Fragment]:
        """Get analyzed fragments."""

    @abstractmethod
    def get_fragment(self, fragment_id: str) -> Fragment | None:
        """Get a fragment by id."""

    @abstractmethod
    def save_event(self, event: Event) -> str:
        """Save an event and return its id."""

    @abstractmethod
    def get_events(self, trend_id: str | None = None, limit: int = 100) -> list[Event]:
        """Get events."""

    @abstractmethod
    def close(self) -> None:
        """Close the storage backend."""

    @abstractmethod
    def get_stats(self) -> dict[str, Any]:
        """Return storage statistics."""
