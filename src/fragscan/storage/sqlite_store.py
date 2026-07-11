"""SQLite storage implementation."""

from __future__ import annotations

import json
import sqlite3
from datetime import datetime
from pathlib import Path
from typing import Any

from fragscan.config import settings
from fragscan.models import (
    Entity,
    Event,
    Fragment,
    FragmentDomain,
    RawItem,
    Source,
    SourceType,
    Trend,
)
from fragscan.storage.base import BaseStore


class SQLiteStore(BaseStore):
    """SQLite-backed store for the fragscan pipeline."""

    def __init__(self, db_path: str | None = None) -> None:
        if db_path is None:
            db_path = settings.database_url.replace("sqlite:///", "")
        Path(db_path).parent.mkdir(parents=True, exist_ok=True)
        self.conn = sqlite3.connect(db_path, check_same_thread=False)
        self.conn.row_factory = sqlite3.Row
        self.init()

    def init(self) -> None:
        schema = """
        CREATE TABLE IF NOT EXISTS sources (
            id TEXT PRIMARY KEY,
            name TEXT NOT NULL,
            source_type TEXT NOT NULL,
            enabled INTEGER DEFAULT 1,
            config TEXT NOT NULL,
            scan_interval_minutes INTEGER DEFAULT 60,
            domains TEXT
        );

        CREATE TABLE IF NOT EXISTS trends (
            id TEXT PRIMARY KEY,
            name TEXT NOT NULL,
            keywords TEXT NOT NULL,
            description TEXT,
            active INTEGER DEFAULT 1,
            priority INTEGER DEFAULT 1,
            created_at TEXT NOT NULL,
            updated_at TEXT NOT NULL
        );

        CREATE TABLE IF NOT EXISTS raw_items (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            source_id TEXT NOT NULL,
            title TEXT NOT NULL,
            content TEXT NOT NULL,
            url TEXT,
            published_at TEXT,
            fetched_at TEXT NOT NULL,
            raw_metadata TEXT NOT NULL
        );

        CREATE TABLE IF NOT EXISTS fragments (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            raw_item_id INTEGER,
            source_id TEXT NOT NULL,
            headline TEXT NOT NULL,
            summary TEXT NOT NULL,
            why_selected TEXT NOT NULL,
            importance TEXT NOT NULL,
            impact TEXT NOT NULL,
            entities TEXT NOT NULL,
            capabilities TEXT NOT NULL,
            locations TEXT NOT NULL,
            domains TEXT NOT NULL,
            trend_ids TEXT NOT NULL,
            confidence_score REAL DEFAULT 0.5,
            trend_relevance_score REAL DEFAULT 0.0,
            published_at TEXT,
            analyzed_at TEXT NOT NULL,
            raw_metadata TEXT NOT NULL
        );

        CREATE TABLE IF NOT EXISTS events (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            title TEXT NOT NULL,
            description TEXT NOT NULL,
            start_date TEXT,
            end_date TEXT,
            entities TEXT NOT NULL,
            locations TEXT NOT NULL,
            domains TEXT NOT NULL,
            trend_ids TEXT NOT NULL,
            fragment_ids TEXT NOT NULL,
            created_at TEXT NOT NULL
        );
        """
        self.conn.executescript(schema)
        self.conn.commit()

    def _to_json(self, obj: Any) -> str:
        return json.dumps(obj, default=str, ensure_ascii=False)

    def _from_json(self, s: str) -> Any:
        return json.loads(s) if s else {}

    def save_source(self, source: Source) -> None:
        self.conn.execute(
            """
            INSERT OR REPLACE INTO sources
            (id, name, source_type, enabled, config, scan_interval_minutes, domains)
            VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
            (
                source.id,
                source.name,
                source.source_type.value,
                1 if source.enabled else 0,
                self._to_json(source.config),
                source.scan_interval_minutes,
                self._to_json([d.value for d in source.domains]),
            ),
        )
        self.conn.commit()

    def get_sources(self, enabled_only: bool = False) -> list[Source]:
        sql = "SELECT * FROM sources"
        if enabled_only:
            sql += " WHERE enabled = 1"
        rows = self.conn.execute(sql).fetchall()
        return [self._row_to_source(r) for r in rows]

    def _row_to_source(self, row: sqlite3.Row) -> Source:
        return Source(
            id=row["id"],
            name=row["name"],
            source_type=SourceType(row["source_type"]),
            enabled=bool(row["enabled"]),
            config=self._from_json(row["config"]),
            scan_interval_minutes=row["scan_interval_minutes"],
            domains=[FragmentDomain(d) for d in self._from_json(row["domains"]) or []],
        )

    def save_trend(self, trend: Trend) -> None:
        self.conn.execute(
            """
            INSERT OR REPLACE INTO trends
            (id, name, keywords, description, active, priority, created_at, updated_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                trend.id,
                trend.name,
                self._to_json(trend.keywords),
                trend.description,
                1 if trend.active else 0,
                trend.priority,
                trend.created_at.isoformat(),
                trend.updated_at.isoformat(),
            ),
        )
        self.conn.commit()

    def get_trends(self, active_only: bool = True) -> list[Trend]:
        sql = "SELECT * FROM trends"
        if active_only:
            sql += " WHERE active = 1"
        rows = self.conn.execute(sql).fetchall()
        return [self._row_to_trend(r) for r in rows]

    def get_trend(self, trend_id: str) -> Trend | None:
        row = self.conn.execute("SELECT * FROM trends WHERE id = ?", (trend_id,)).fetchone()
        return self._row_to_trend(row) if row else None

    def _row_to_trend(self, row: sqlite3.Row) -> Trend:
        return Trend(
            id=row["id"],
            name=row["name"],
            keywords=self._from_json(row["keywords"]),
            description=row["description"] or "",
            active=bool(row["active"]),
            priority=row["priority"],
            created_at=datetime.fromisoformat(row["created_at"]),
            updated_at=datetime.fromisoformat(row["updated_at"]),
        )

    def save_raw_item(self, raw_item: RawItem) -> str:
        cur = self.conn.execute(
            """
            INSERT INTO raw_items
            (source_id, title, content, url, published_at, fetched_at, raw_metadata)
            VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
            (
                raw_item.source_id,
                raw_item.title,
                raw_item.content,
                raw_item.url,
                raw_item.published_at.isoformat() if raw_item.published_at else None,
                raw_item.fetched_at.isoformat(),
                self._to_json(raw_item.raw_metadata),
            ),
        )
        self.conn.commit()
        return str(cur.lastrowid)

    def get_raw_items(self, source_id: str | None = None, limit: int = 100) -> list[RawItem]:
        sql = "SELECT * FROM raw_items"
        params: list[Any] = []
        if source_id:
            sql += " WHERE source_id = ?"
            params.append(source_id)
        sql += " ORDER BY fetched_at DESC LIMIT ?"
        params.append(limit)
        rows = self.conn.execute(sql, params).fetchall()
        return [self._row_to_raw_item(r) for r in rows]

    def _row_to_raw_item(self, row: sqlite3.Row) -> RawItem:
        return RawItem(
            id=str(row["id"]),
            source_id=row["source_id"],
            title=row["title"],
            content=row["content"],
            url=row["url"],
            published_at=(
                datetime.fromisoformat(row["published_at"]) if row["published_at"] else None
            ),
            fetched_at=datetime.fromisoformat(row["fetched_at"]),
            raw_metadata=self._from_json(row["raw_metadata"]),
        )

    def save_fragment(self, fragment: Fragment) -> str:
        cur = self.conn.execute(
            """
            INSERT INTO fragments
            (raw_item_id, source_id, headline, summary, why_selected, importance, impact,
             entities, capabilities, locations, domains, trend_ids, confidence_score,
             trend_relevance_score, published_at, analyzed_at, raw_metadata)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                fragment.raw_item_id,
                fragment.source_id,
                fragment.headline,
                fragment.summary,
                fragment.why_selected,
                fragment.importance,
                fragment.impact,
                self._to_json([e.model_dump() for e in fragment.entities]),
                self._to_json(fragment.capabilities),
                self._to_json(fragment.locations),
                self._to_json([d.value for d in fragment.domains]),
                self._to_json(fragment.trend_ids),
                fragment.confidence_score,
                fragment.trend_relevance_score,
                fragment.published_at.isoformat() if fragment.published_at else None,
                fragment.analyzed_at.isoformat(),
                self._to_json(fragment.raw_metadata),
            ),
        )
        self.conn.commit()
        return str(cur.lastrowid)

    def get_fragments(
        self,
        trend_id: str | None = None,
        domain: str | None = None,
        limit: int = 100,
    ) -> list[Fragment]:
        sql = "SELECT * FROM fragments"
        params: list[Any] = []
        conditions: list[str] = []
        if trend_id:
            conditions.append("trend_ids LIKE ?")
            params.append(f'%"{trend_id}"%')
        if domain:
            conditions.append("domains LIKE ?")
            params.append(f'%"{domain}"%')
        if conditions:
            sql += " WHERE " + " AND ".join(conditions)
        sql += " ORDER BY analyzed_at DESC LIMIT ?"
        params.append(limit)
        rows = self.conn.execute(sql, params).fetchall()
        return [self._row_to_fragment(r) for r in rows]

    def get_fragment(self, fragment_id: str) -> Fragment | None:
        row = self.conn.execute("SELECT * FROM fragments WHERE id = ?", (fragment_id,)).fetchone()
        return self._row_to_fragment(row) if row else None

    def _row_to_fragment(self, row: sqlite3.Row) -> Fragment:
        entities = [Entity(**e) for e in self._from_json(row["entities"]) or []]
        return Fragment(
            id=str(row["id"]),
            raw_item_id=str(row["raw_item_id"]) if row["raw_item_id"] else None,
            source_id=row["source_id"],
            headline=row["headline"],
            summary=row["summary"],
            why_selected=row["why_selected"],
            importance=row["importance"],
            impact=row["impact"],
            entities=entities,
            capabilities=self._from_json(row["capabilities"]) or [],
            locations=self._from_json(row["locations"]) or [],
            domains=[FragmentDomain(d) for d in self._from_json(row["domains"]) or []],
            trend_ids=self._from_json(row["trend_ids"]) or [],
            confidence_score=row["confidence_score"],
            trend_relevance_score=row["trend_relevance_score"],
            published_at=(
                datetime.fromisoformat(row["published_at"]) if row["published_at"] else None
            ),
            analyzed_at=datetime.fromisoformat(row["analyzed_at"]),
            raw_metadata=self._from_json(row["raw_metadata"]),
        )

    def save_event(self, event: Event) -> str:
        cur = self.conn.execute(
            """
            INSERT INTO events
            (title, description, start_date, end_date, entities, locations, domains,
             trend_ids, fragment_ids, created_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                event.title,
                event.description,
                event.start_date.isoformat() if event.start_date else None,
                event.end_date.isoformat() if event.end_date else None,
                self._to_json([e.model_dump() for e in event.entities]),
                self._to_json(event.locations),
                self._to_json([d.value for d in event.domains]),
                self._to_json(event.trend_ids),
                self._to_json(event.fragment_ids),
                event.created_at.isoformat(),
            ),
        )
        self.conn.commit()
        return str(cur.lastrowid)

    def get_events(self, trend_id: str | None = None, limit: int = 100) -> list[Event]:
        sql = "SELECT * FROM events"
        params: list[Any] = []
        if trend_id:
            sql += " WHERE trend_ids LIKE ?"
            params.append(f'%"{trend_id}"%')
        sql += " ORDER BY created_at DESC LIMIT ?"
        params.append(limit)
        rows = self.conn.execute(sql, params).fetchall()
        return [self._row_to_event(r) for r in rows]

    def _row_to_event(self, row: sqlite3.Row) -> Event:
        return Event(
            id=str(row["id"]),
            title=row["title"],
            description=row["description"],
            start_date=datetime.fromisoformat(row["start_date"]) if row["start_date"] else None,
            end_date=datetime.fromisoformat(row["end_date"]) if row["end_date"] else None,
            entities=[Entity(**e) for e in self._from_json(row["entities"]) or []],
            locations=self._from_json(row["locations"]) or [],
            domains=[FragmentDomain(d) for d in self._from_json(row["domains"]) or []],
            trend_ids=self._from_json(row["trend_ids"]) or [],
            fragment_ids=self._from_json(row["fragment_ids"]) or [],
            created_at=datetime.fromisoformat(row["created_at"]),
        )

    def close(self) -> None:
        self.conn.close()

    def get_stats(self) -> dict[str, Any]:
        cur = self.conn.cursor()
        stats = {}
        for table in ["sources", "trends", "raw_items", "fragments", "events"]:
            count = cur.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0]
            stats[table] = count
        return stats
