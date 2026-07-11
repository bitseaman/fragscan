"""Command-line interface for fragscan."""

from __future__ import annotations

import asyncio
import json
from pathlib import Path
from typing import Any

import click

from fragscan.config import settings
from fragscan.models import FragmentDomain, Source, SourceType, Trend
from fragscan.pipeline import Pipeline
from fragscan.storage.sqlite_store import SQLiteStore


@click.group()
@click.option("--data-dir", default=None, help="Data directory")
@click.pass_context
def cli(ctx: click.Context, data_dir: str | None) -> None:
    """fragscan CLI: scan, analyze, and correlate intelligence fragments."""
    if data_dir:
        settings.data_dir = Path(data_dir)
    ctx.ensure_object(dict)


@cli.command()
@click.option("--id", "source_id", required=True, help="Source identifier")
@click.option("--name", required=True, help="Source name")
@click.option(
    "--type",
    "source_type",
    default="rss",
    type=click.Choice(["rss", "manual", "web_search"]),
)
@click.option("--url", default=None, help="URL for RSS/manual source")
@click.option("--keyword", "keywords", multiple=True, help="Keywords for web search source")
@click.option(
    "--domain",
    "domains",
    multiple=True,
    type=click.Choice([d.value for d in FragmentDomain]),
)
def add_source(
    source_id: str,
    name: str,
    source_type: str,
    url: str | None,
    keywords: tuple[str, ...],
    domains: tuple[str, ...],
) -> None:
    """Add a new information source."""
    config: dict[str, Any] = {}
    if url:
        config["url"] = url
    if keywords:
        config["keywords"] = list(keywords)
    source = Source(
        id=source_id,
        name=name,
        source_type=SourceType(source_type),
        config=config,
        domains=[FragmentDomain(d) for d in domains],
    )
    store = SQLiteStore()
    store.save_source(source)
    store.close()
    click.echo(f"Added source {source_id} ({source_type})")


@cli.command()
@click.option("--id", "trend_id", required=True, help="Trend identifier")
@click.option("--name", required=True, help="Trend name")
@click.option("--keyword", "keywords", multiple=True, required=True, help="Trend keywords")
@click.option("--description", default="", help="Trend description")
@click.option("--priority", default=1, type=int, help="Priority 1-10")
@click.option("--active/--inactive", default=True, help="Active status")
def add_trend(
    trend_id: str,
    name: str,
    keywords: tuple[str, ...],
    description: str,
    priority: int,
    active: bool,
) -> None:
    """Add a new super trend."""
    trend = Trend(
        id=trend_id,
        name=name,
        keywords=list(keywords),
        description=description,
        active=active,
        priority=priority,
    )
    store = SQLiteStore()
    store.save_trend(trend)
    store.close()
    click.echo(f"Added trend {trend_id}: {name}")


@cli.command()
def init() -> None:
    """Initialize fragscan with default sources and trends."""
    settings.ensure_dirs()
    store = SQLiteStore()

    # Default AI super trend
    ai_trend = Trend(
        id="ai",
        name="Artificial Intelligence",
        keywords=[
            "AI",
            "artificial intelligence",
            "LLM",
            "large language model",
            "machine learning",
            "deep learning",
            "GPU",
            "semiconductor",
            "chip",
            "compute",
            "agent",
        ],
        description=(
            "The current super trend: artificial intelligence and its impact on "
            "technology, economy, military, and society."
        ),
        priority=10,
    )
    store.save_trend(ai_trend)

    # Default sources
    demo_source = Source(
        id="manual-demo",
        name="Manual Demo",
        source_type=SourceType.MANUAL,
        config={
            "title": "Manual Demo",
            "contents": [],
        },
        domains=[FragmentDomain.MILITARY, FragmentDomain.TECHNOLOGY, FragmentDomain.ECONOMIC],
    )
    store.save_source(demo_source)

    # RSS examples
    store.save_source(
        Source(
            id="rss-defenseone",
            name="Defense One",
            source_type=SourceType.RSS,
            config={"url": "https://www.defenseone.com/feed/"},
            domains=[FragmentDomain.MILITARY, FragmentDomain.TECHNOLOGY],
        )
    )
    store.save_source(
        Source(
            id="rss-reuters-tech",
            name="Reuters Technology",
            source_type=SourceType.RSS,
            config={"url": "https://www.reutersagency.com/feed/?best-topics=tech"},
            domains=[FragmentDomain.TECHNOLOGY, FragmentDomain.ECONOMIC],
        )
    )

    store.close()
    click.echo("Initialized fragscan with default AI trend and sample sources.")


@cli.command()
@click.option("--source", "source_id", default=None, help="Limit scan to one source")
@click.pass_context
def scan(ctx: click.Context, source_id: str | None) -> None:
    """Run scanners and fetch raw items."""

    async def _scan() -> None:
        pipeline = Pipeline()
        pipeline.load_sources()
        items = await pipeline.scan(source_id=source_id)
        await pipeline.close()
        click.echo(f"Fetched {len(items)} raw items")

    asyncio.run(_scan())


@cli.command()
@click.option("--source", "source_id", default=None, help="Limit to one source")
@click.pass_context
def run(ctx: click.Context, source_id: str | None) -> None:
    """Run full pipeline: scan, analyze, correlate."""

    async def _run() -> None:
        pipeline = Pipeline()
        result = await pipeline.run(source_id=source_id)
        await pipeline.close()
        click.echo(json.dumps(result, indent=2, default=str))

    asyncio.run(_run())


@cli.command()
@click.option("--trend", "trend_id", default=None, help="Filter by trend")
@click.option("--limit", default=20, help="Number of fragments")
def list_fragments(trend_id: str | None, limit: int) -> None:
    """List analyzed fragments."""
    store = SQLiteStore()
    fragments = store.get_fragments(trend_id=trend_id, limit=limit)
    store.close()
    for frag in fragments:
        click.echo(f"[{frag.id}] {frag.headline}")
        click.echo(
            f"    domains={', '.join(d.value for d in frag.domains)} "
            f"trends={frag.trend_ids} relevance={frag.trend_relevance_score}"
        )


@cli.command()
@click.argument("fragment_id")
def show_fragment(fragment_id: str) -> None:
    """Show detailed analysis of a fragment."""
    store = SQLiteStore()
    fragment = store.get_fragment(fragment_id)
    store.close()
    if not fragment:
        click.echo(f"Fragment {fragment_id} not found")
        return
    click.echo(f"Headline: {fragment.headline}")
    click.echo(f"Summary: {fragment.summary}")
    click.echo(f"Why selected: {fragment.why_selected}")
    click.echo(f"Importance: {fragment.importance}")
    click.echo(f"Impact: {fragment.impact}")
    click.echo(f"Entities: {', '.join(e.name for e in fragment.entities)}")
    click.echo(f"Capabilities: {', '.join(fragment.capabilities)}")
    click.echo(f"Locations: {', '.join(fragment.locations)}")
    click.echo(f"Domains: {', '.join(d.value for d in fragment.domains)}")
    click.echo(
        f"Confidence: {fragment.confidence_score} Relevance: {fragment.trend_relevance_score}"
    )


@cli.command()
@click.option("--trend", "trend_id", default=None, help="Trend for report")
@click.option("--output", "-o", default=None, help="Output file")
def report(trend_id: str | None, output: str | None) -> None:
    """Generate an analysis report."""
    pipeline = Pipeline()
    rpt = pipeline.generate_report(trend_id=trend_id)
    pipeline.store.close()
    text = rpt.summary + "\n\nKey Entities:\n"
    text += "\n".join(f"- {e.name} ({e.entity_type})" for e in rpt.key_entities)
    text += "\n\nTop Fragments:\n"
    for frag in rpt.fragments[:10]:
        text += f"\n## {frag.headline}\n"
        text += f"Why selected: {frag.why_selected}\n"
        text += f"Importance: {frag.importance}\n"
        text += f"Impact: {frag.impact}\n"
    if output:
        with open(output, "w", encoding="utf-8") as f:
            f.write(text)
        click.echo(f"Report written to {output}")
    else:
        click.echo(text)


@cli.command()
def stats() -> None:
    """Show storage statistics."""
    store = SQLiteStore()
    click.echo(json.dumps(store.get_stats(), indent=2))
    store.close()


@cli.command()
@click.argument("file_path", type=click.Path(exists=True))
@click.option("--source", "source_id", default="manual-demo", help="Source id")
def ingest(file_path: str, source_id: str) -> None:
    """Ingest text content from a file as a manual source and run analysis."""

    async def _ingest() -> None:
        with open(file_path, encoding="utf-8") as f:
            content = f.read()
        store = SQLiteStore()
        source = store._row_to_source(
            store.conn.execute("SELECT * FROM sources WHERE id = ?", (source_id,)).fetchone()
        )
        from datetime import datetime

        from fragscan.models import RawItem

        raw = RawItem(
            source_id=source.id,
            title="Ingested from file",
            content=content,
            url=None,
            published_at=datetime.utcnow(),
            raw_metadata={"file_path": file_path},
        )
        raw_id = store.save_raw_item(raw)
        raw.id = raw_id
        pipeline = Pipeline(store=store)
        fragments = await pipeline.analyze([raw])
        await pipeline.close()
        for frag in fragments:
            click.echo(f"Fragment {frag.id}: {frag.headline}")

    asyncio.run(_ingest())


def main() -> None:
    cli()


if __name__ == "__main__":
    main()
