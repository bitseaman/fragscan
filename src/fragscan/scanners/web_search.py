"""Web search scanner using a search API.

This is a placeholder that can be wired to a search provider (SerpAPI, Bing, Tavily, etc.).
For the MVP, it can be configured with a search API key or mock results.
"""

from __future__ import annotations

from datetime import datetime

from fragscan.models import RawItem
from fragscan.scanners.base import BaseScanner


class WebSearchScanner(BaseScanner):
    """Scanner that searches the web for configured keywords."""

    async def scan(self, limit: int = 50) -> list[RawItem]:
        keywords = self.source.config.get("keywords", [])
        if not keywords:
            return []
        # TODO: integrate with a real search API (SerpAPI, Bing, Tavily, etc.)
        # For now, return a placeholder item explaining that configuration is required.
        return [
            RawItem(
                source_id=self.source.id,
                title=f"Web search placeholder for: {', '.join(keywords)}",
                content=(
                    "This is a placeholder raw item. To enable live web search, "
                    "configure a search API key in the source config and implement "
                    "the provider-specific call in WebSearchScanner.scan()."
                ),
                url=None,
                published_at=datetime.utcnow(),
                raw_metadata={"keywords": keywords, "limit": limit},
            )
        ]
