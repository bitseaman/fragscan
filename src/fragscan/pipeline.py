"""Main pipeline orchestrating scanners, analysis, and storage."""

from __future__ import annotations

from typing import Any

from fragscan.analysis.fragment_analyzer import FragmentAnalyzer
from fragscan.analysis.trend_matcher import TrendMatcher
from fragscan.config import settings
from fragscan.models import AnalysisReport, Event, Fragment, RawItem
from fragscan.scanners.base import BaseScanner
from fragscan.scanners.manual import ManualScanner
from fragscan.scanners.rss import RSSScanner
from fragscan.scanners.web_search import WebSearchScanner
from fragscan.storage.base import BaseStore
from fragscan.storage.sqlite_store import SQLiteStore

SCANNER_REGISTRY = {
    "rss": RSSScanner,
    "manual": ManualScanner,
    "web_search": WebSearchScanner,
}


class Pipeline:
    """End-to-end pipeline for scanning, analyzing, and storing intelligence fragments."""

    def __init__(
        self,
        store: BaseStore | None = None,
        analyzer: FragmentAnalyzer | None = None,
    ) -> None:
        settings.ensure_dirs()
        self.store = store or SQLiteStore()
        self.analyzer = analyzer or FragmentAnalyzer()
        self.trend_matcher = TrendMatcher()
        self._scanners: list[BaseScanner] = []

    def register_scanner(self, scanner: BaseScanner) -> None:
        self._scanners.append(scanner)

    def load_sources(self) -> None:
        for source in self.store.get_sources(enabled_only=True):
            cls = SCANNER_REGISTRY.get(source.source_type.value)
            if cls:
                self.register_scanner(cls(source))  # type: ignore[abstract]

    async def scan(self, source_id: str | None = None) -> list[RawItem]:
        """Run all registered scanners and save raw items."""
        items: list[RawItem] = []
        for scanner in self._scanners:
            if source_id and scanner.source.id != source_id:
                continue
            try:
                fetched = await scanner.scan()
                for raw in fetched:
                    raw.source_id = scanner.source.id
                    raw_id = self.store.save_raw_item(raw)
                    raw.id = raw_id
                    items.append(raw)
            except Exception as exc:
                print(f"Scanner {scanner.source.id} failed: {exc}")
        return items

    async def analyze(self, raw_items: list[RawItem] | None = None) -> list[Fragment]:
        """Analyze raw items and save fragments."""
        if raw_items is None:
            raw_items = self.store.get_raw_items(limit=1000)
        trends = self.store.get_trends(active_only=True)
        fragments = []
        for raw in raw_items:
            try:
                fragment = await self.analyzer.analyze(raw, trends=trends)
                fragment.raw_item_id = raw.id
                fragment_id = self.store.save_fragment(fragment)
                fragment.id = fragment_id
                fragments.append(fragment)
            except Exception as exc:
                print(f"Analysis failed for raw item {raw.id}: {exc}")
        return fragments

    async def correlate(self, fragments: list[Fragment] | None = None) -> list[Event]:
        """Build events from fragments and save them."""
        if fragments is None:
            fragments = self.store.get_fragments(limit=1000)
        trends = self.store.get_trends(active_only=True)
        events = self.trend_matcher.correlate(fragments, trends)
        for event in events:
            self.store.save_event(event)
        return events

    async def run(self, source_id: str | None = None) -> dict[str, Any]:
        """Run full pipeline: scan -> analyze -> correlate."""
        self.load_sources()
        raw_items = await self.scan(source_id=source_id)
        fragments = await self.analyze(raw_items)
        events = await self.correlate(fragments)
        return {
            "raw_items": len(raw_items),
            "fragments": len(fragments),
            "events": len(events),
            "stats": self.store.get_stats(),
        }

    def generate_report(self, trend_id: str | None = None) -> AnalysisReport:
        """Generate a report for a trend or all trends."""
        trend = self.store.get_trend(trend_id) if trend_id else None
        if trend:
            fragments = self.store.get_fragments(trend_id=trend.id, limit=100)
            events = self.store.get_events(trend_id=trend.id, limit=100)
        else:
            fragments = self.store.get_fragments(limit=100)
            events = self.store.get_events(limit=100)
        summary = self.trend_matcher.summarize_trend(fragments, trend or self.store.get_trends()[0])
        key_entities = self.trend_matcher.top_entities(fragments)
        return AnalysisReport(
            trend=trend,
            fragments=fragments,
            summary=summary,
            key_entities=key_entities,
            key_events=events,
        )

    async def close(self) -> None:
        await self.analyzer.close()
        for scanner in self._scanners:
            await scanner.close()
        self.store.close()
