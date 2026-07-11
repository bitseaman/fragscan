"""Manual input scanner for testing."""

from __future__ import annotations

from datetime import datetime

from fragscan.models import RawItem
from fragscan.scanners.base import BaseScanner


class ManualScanner(BaseScanner):
    """Scanner that returns content from the source config."""

    async def scan(self, limit: int = 50) -> list[RawItem]:
        contents = self.source.config.get("contents", [])
        if not isinstance(contents, list):
            contents = [contents]
        items = []
        for idx, content in enumerate(contents[:limit]):
            title = self.source.config.get("title", "Manual input")
            if len(contents) > 1:
                title = f"{title} #{idx + 1}"
            items.append(
                RawItem(
                    source_id=self.source.id,
                    title=title,
                    content=content,
                    url=self.source.config.get("url"),
                    published_at=datetime.utcnow(),
                    raw_metadata={"manual": True},
                )
            )
        return items
