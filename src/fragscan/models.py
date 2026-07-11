"""Pydantic models for the fragscan intelligence pipeline."""

from __future__ import annotations

from datetime import datetime
from enum import Enum
from typing import Any

from pydantic import BaseModel, ConfigDict, Field


class FragmentDomain(str, Enum):
    ECONOMIC = "economic"
    MILITARY = "military"
    TECHNOLOGY = "technology"
    POLITICAL = "political"
    SOCIAL = "social"
    ENVIRONMENTAL = "environmental"


class EntityType(str, Enum):
    COMPANY = "company"
    GOVERNMENT = "government"
    MILITARY = "military"
    PERSON = "person"
    TECHNOLOGY = "technology"
    FACILITY = "facility"
    ORGANIZATION = "organization"
    EVENT = "event"


class SourceType(str, Enum):
    RSS = "rss"
    WEB_SEARCH = "web_search"
    MANUAL = "manual"
    GOVERNMENT_CONTRACT = "government_contract"
    SEC_FILING = "sec_filing"
    TWITTER = "twitter"
    CUSTOM = "custom"


class Source(BaseModel):
    """A configurable information source."""

    model_config = ConfigDict(extra="allow")

    id: str = Field(..., description="Unique source identifier")
    name: str = Field(..., description="Human-readable name")
    source_type: SourceType
    enabled: bool = True
    config: dict[str, Any] = Field(default_factory=dict)
    scan_interval_minutes: int = Field(default=60, ge=1)
    domains: list[FragmentDomain] = Field(default_factory=list)


class Trend(BaseModel):
    """A super trend that can be dynamically updated."""

    model_config = ConfigDict(extra="allow")

    id: str = Field(..., description="Unique trend identifier")
    name: str = Field(..., description="Human-readable trend name")
    keywords: list[str] = Field(..., description="Keywords for matching")
    description: str = ""
    active: bool = True
    priority: int = Field(default=1, ge=1, le=10)
    created_at: datetime = Field(default_factory=datetime.utcnow)
    updated_at: datetime = Field(default_factory=datetime.utcnow)


class RawItem(BaseModel):
    """A raw item fetched from a source before analysis."""

    model_config = ConfigDict(extra="allow")

    id: str | None = None
    source_id: str
    title: str
    content: str
    url: str | None = None
    published_at: datetime | None = None
    fetched_at: datetime = Field(default_factory=datetime.utcnow)
    raw_metadata: dict[str, Any] = Field(default_factory=dict)


class Entity(BaseModel):
    """An extracted entity from a fragment."""

    name: str
    entity_type: EntityType
    aliases: list[str] = Field(default_factory=list)


class Fragment(BaseModel):
    """An analyzed intelligence fragment."""

    model_config = ConfigDict(extra="allow")

    id: str | None = None
    raw_item_id: str | None = None
    source_id: str
    headline: str
    summary: str
    why_selected: str = Field(..., description="Why this fragment was selected")
    importance: str = Field(..., description="Why this fragment is important")
    impact: str = Field(..., description="Subsequent impact and influence")
    entities: list[Entity] = Field(default_factory=list)
    capabilities: list[str] = Field(default_factory=list)
    locations: list[str] = Field(default_factory=list)
    domains: list[FragmentDomain] = Field(default_factory=list)
    trend_ids: list[str] = Field(default_factory=list)
    confidence_score: float = Field(default=0.5, ge=0.0, le=1.0)
    trend_relevance_score: float = Field(default=0.0, ge=0.0, le=1.0)
    published_at: datetime | None = None
    analyzed_at: datetime = Field(default_factory=datetime.utcnow)
    raw_metadata: dict[str, Any] = Field(default_factory=dict)


class Event(BaseModel):
    """A correlated event built from multiple fragments."""

    id: str | None = None
    title: str
    description: str
    start_date: datetime | None = None
    end_date: datetime | None = None
    entities: list[Entity] = Field(default_factory=list)
    locations: list[str] = Field(default_factory=list)
    domains: list[FragmentDomain] = Field(default_factory=list)
    trend_ids: list[str] = Field(default_factory=list)
    fragment_ids: list[str] = Field(default_factory=list)
    created_at: datetime = Field(default_factory=datetime.utcnow)


class AnalysisReport(BaseModel):
    """A report summarizing fragments for a trend or query."""

    trend: Trend | None = None
    generated_at: datetime = Field(default_factory=datetime.utcnow)
    fragments: list[Fragment] = Field(default_factory=list)
    summary: str = ""
    key_entities: list[Entity] = Field(default_factory=list)
    key_events: list[Event] = Field(default_factory=list)
    risk_signals: list[str] = Field(default_factory=list)
    opportunity_signals: list[str] = Field(default_factory=list)
