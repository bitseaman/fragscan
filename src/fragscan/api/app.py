"""FastAPI app for fragscan."""

from __future__ import annotations

from contextlib import asynccontextmanager
from typing import Any

from fastapi import FastAPI, HTTPException

from fragscan.config import settings
from fragscan.models import Source, Trend
from fragscan.pipeline import Pipeline
from fragscan.storage.sqlite_store import SQLiteStore


@asynccontextmanager
async def lifespan(app: FastAPI):  # type: ignore[no-untyped-def]
    """Application lifespan handler."""
    settings.ensure_dirs()
    pipeline = Pipeline()
    app.state.pipeline = pipeline
    yield
    await pipeline.close()


app = FastAPI(
    title="fragscan",
    description="Automated intelligence fragment scanning and analysis.",
    version="0.1.0",
    lifespan=lifespan,
)


@app.get("/health")
async def health() -> dict[str, Any]:
    return {"status": "ok"}


@app.get("/stats")
async def stats() -> dict[str, Any]:
    store = SQLiteStore()
    stats = store.get_stats()
    store.close()
    return stats


@app.get("/fragments")
async def list_fragments(trend_id: str | None = None, limit: int = 20) -> list[dict[str, Any]]:
    store = SQLiteStore()
    fragments = store.get_fragments(trend_id=trend_id, limit=limit)
    store.close()
    return [f.model_dump() for f in fragments]


@app.get("/fragments/{fragment_id}")
async def get_fragment(fragment_id: str) -> dict[str, Any]:
    store = SQLiteStore()
    fragment = store.get_fragment(fragment_id)
    store.close()
    if not fragment:
        raise HTTPException(status_code=404, detail="Fragment not found")
    return fragment.model_dump()


@app.post("/sources")
async def create_source(source: Source) -> dict[str, Any]:
    store = SQLiteStore()
    store.save_source(source)
    store.close()
    return {"id": source.id, "status": "created"}


@app.get("/sources")
async def list_sources() -> list[dict[str, Any]]:
    store = SQLiteStore()
    sources = store.get_sources()
    store.close()
    return [s.model_dump() for s in sources]


@app.post("/trends")
async def create_trend(trend: Trend) -> dict[str, Any]:
    store = SQLiteStore()
    store.save_trend(trend)
    store.close()
    return {"id": trend.id, "status": "created"}


@app.get("/trends")
async def list_trends() -> list[dict[str, Any]]:
    store = SQLiteStore()
    trends = store.get_trends(active_only=False)
    store.close()
    return [t.model_dump() for t in trends]


@app.post("/run")
async def run_pipeline(source_id: str | None = None) -> dict[str, Any]:
    pipeline: Pipeline = app.state.pipeline
    result = await pipeline.run(source_id=source_id)
    return result


@app.post("/analyze")
async def analyze_text(title: str, content: str, source_id: str = "manual-api") -> dict[str, Any]:
    from datetime import datetime

    from fragscan.models import RawItem

    pipeline: Pipeline = app.state.pipeline
    raw = RawItem(
        source_id=source_id,
        title=title,
        content=content,
        url=None,
        published_at=datetime.utcnow(),
    )
    raw.id = pipeline.store.save_raw_item(raw)
    fragments = await pipeline.analyze([raw])
    return {"fragments": [f.model_dump() for f in fragments]}


@app.get("/reports/{trend_id}")
async def get_report(trend_id: str) -> dict[str, Any]:
    pipeline: Pipeline = app.state.pipeline
    report = pipeline.generate_report(trend_id=trend_id)
    return report.model_dump()


if __name__ == "__main__":
    import uvicorn

    uvicorn.run(app, host=settings.api_host, port=settings.api_port)
