"""Basic pipeline tests."""

from __future__ import annotations

import pytest

from fragscan.analysis.fragment_analyzer import FragmentAnalyzer
from fragscan.analysis.trend_matcher import TrendMatcher
from fragscan.llm.mock_client import MockLLMClient
from fragscan.models import Fragment, FragmentDomain, RawItem, Trend
from fragscan.storage.sqlite_store import SQLiteStore


@pytest.fixture
def store(tmp_path):
    db_path = tmp_path / "test.db"
    store = SQLiteStore(str(db_path))
    yield store
    store.close()


def test_store_init(store):
    stats = store.get_stats()
    assert stats["sources"] == 0
    assert stats["trends"] == 0


def test_trend_roundtrip(store):
    trend = Trend(id="ai", name="AI", keywords=["AI", "LLM"])
    store.save_trend(trend)
    fetched = store.get_trend("ai")
    assert fetched is not None
    assert fetched.name == "AI"


def test_raw_item_roundtrip(store):
    from datetime import datetime

    raw = RawItem(
        source_id="manual",
        title="Test",
        content="AI is transforming military surveillance.",
        published_at=datetime.utcnow(),
    )
    raw_id = store.save_raw_item(raw)
    items = store.get_raw_items()
    assert len(items) == 1
    assert items[0].id == raw_id


@pytest.mark.asyncio
async def test_fragment_analyzer():
    analyzer = FragmentAnalyzer(llm_client=MockLLMClient())
    raw = RawItem(
        source_id="manual",
        title="Balloon ISR",
        content="World View Stratollite balloons were integrated into US ISR during the Iran war.",
    )
    trends = [Trend(id="ai", name="AI", keywords=["AI"])]
    fragment = await analyzer.analyze(raw, trends=trends)
    assert fragment.headline
    assert fragment.why_selected
    assert fragment.importance
    assert fragment.impact
    await analyzer.close()


@pytest.mark.asyncio
async def test_trend_matcher():
    matcher = TrendMatcher()
    trend = Trend(id="ai", name="AI", keywords=["AI"])
    fragment = Fragment(
        source_id="manual",
        headline="AI in drones",
        summary="AI is used in military drones.",
        why_selected="test",
        importance="test",
        impact="test",
        trend_ids=["ai"],
        trend_relevance_score=0.8,
        entities=[],
        capabilities=[],
        locations=["Iran"],
        domains=[FragmentDomain.MILITARY, FragmentDomain.TECHNOLOGY],
    )
    score = matcher.score_fragment(fragment, trend)
    assert score > 0


def test_storage_stats(store):
    stats = store.get_stats()
    assert isinstance(stats, dict)
