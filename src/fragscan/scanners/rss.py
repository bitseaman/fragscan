"""RSS/Atom feed scanner."""

from __future__ import annotations

import email.utils
import hashlib
from datetime import datetime

import feedparser  # type: ignore[import-untyped]
import httpx

from fragscan.models import RawItem, Source
from fragscan.scanners.base import BaseScanner


class RSSScanner(BaseScanner):
    """Scanner that fetches and parses RSS/Atom feeds."""

    def __init__(self, source: Source) -> None:
        super().__init__(source)
        self.client = httpx.AsyncClient(timeout=30.0)

    async def scan(self, limit: int = 50) -> list[RawItem]:
        url = self.source.config.get("url")
        if not url:
            return []
        response = await self.client.get(url, follow_redirects=True)
        response.raise_for_status()
        feed = feedparser.parse(response.content)
        items = []
        for entry in feed.entries[:limit]:
            title = entry.get("title", "Untitled")
            content = entry.get("summary", entry.get("description", ""))
            if not content and "content" in entry and entry.content:
                content = entry.content[0].value
            link = entry.get("link")
            published_at = self._parse_date(entry.get("published") or entry.get("updated"))
            raw_id = hashlib.sha256(f"{title}:{link}".encode()).hexdigest()[:16]
            items.append(
                RawItem(
                    id=raw_id,
                    source_id=self.source.id,
                    title=title,
                    content=content,
                    url=link,
                    published_at=published_at,
                    raw_metadata={"feed_title": feed.feed.get("title", "")},
                )
            )
        return items

    def _parse_date(self, value: str | None) -> datetime | None:
        if not value:
            return None
        parsed = email.utils.parsedate_to_datetime(value)
        if parsed:
            return parsed.replace(tzinfo=None)
        return None

    async def close(self) -> None:
        await self.client.aclose()
