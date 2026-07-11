"""Trend matching and correlation logic."""

from __future__ import annotations

from collections import Counter

from fragscan.models import Entity, Event, Fragment, Trend


class TrendMatcher:
    """Matches fragments to trends and builds correlated events."""

    def score_fragment(self, fragment: Fragment, trend: Trend) -> float:
        """Score how relevant a fragment is to a trend."""
        content = (fragment.headline + " " + fragment.summary + " " + fragment.impact).lower()
        score = 0.0
        for keyword in trend.keywords:
            kw = keyword.lower()
            if kw in content:
                score += 1.0
                # Bonus for exact matches in headline
                if kw in fragment.headline.lower():
                    score += 0.5
        score += fragment.trend_relevance_score
        if fragment.trend_ids and trend.id in fragment.trend_ids:
            score += 2.0
        return min(score, 10.0)

    def correlate(
        self,
        fragments: list[Fragment],
        trends: list[Trend],
        time_window_days: int = 60,
    ) -> list[Event]:
        """Build events from fragments that share entities, locations, or capabilities."""
        events = []
        for trend in trends:
            trend_fragments = [f for f in fragments if trend.id in f.trend_ids]
            if len(trend_fragments) < 2:
                continue

            # Group by shared entities
            entity_map: dict[str, list[Fragment]] = {}
            for frag in trend_fragments:
                for entity in frag.entities:
                    key = (entity.name or "").lower()
                    if key:
                        entity_map.setdefault(key, []).append(frag)

            for entity_name, frags in entity_map.items():
                if len(frags) >= 2:
                    # Check time window
                    dates = [f.published_at for f in frags if f.published_at]
                    if dates and (max(dates) - min(dates)).days <= time_window_days:
                        events.append(self._build_event(entity_name, frags, trend))
        return events

    def _build_event(self, entity_name: str, fragments: list[Fragment], trend: Trend) -> Event:
        title = f"{trend.name}: activity around {entity_name}"
        description = (
            f"Detected {len(fragments)} fragments related to '{entity_name}' "
            f"under the trend '{trend.name}'."
        )
        all_entities = []
        for frag in fragments:
            all_entities.extend(frag.entities)
        seen = set()
        unique_entities = []
        for e in all_entities:
            key = (e.name or "").lower()
            if key and key not in seen:
                seen.add(key)
                unique_entities.append(e)

        locations = sorted({loc for frag in fragments for loc in frag.locations})
        domains = sorted({d for frag in fragments for d in frag.domains})
        dates = [f.published_at for f in fragments if f.published_at]
        return Event(
            title=title,
            description=description,
            start_date=min(dates) if dates else None,
            end_date=max(dates) if dates else None,
            entities=unique_entities,
            locations=locations,
            domains=domains,
            trend_ids=[trend.id],
            fragment_ids=[f.id for f in fragments if f.id],
        )

    def summarize_trend(self, fragments: list[Fragment], trend: Trend) -> str:
        """Generate a short summary of a trend based on its fragments."""
        if not fragments:
            return f"No fragments found for trend '{trend.name}'."
        top = sorted(fragments, key=lambda f: f.trend_relevance_score, reverse=True)[:5]
        lines = [f"Trend: {trend.name}"]
        for frag in top:
            lines.append(f"- {frag.headline} (relevance {frag.trend_relevance_score:.2f})")
        return "\n".join(lines)

    def top_entities(self, fragments: list[Fragment], limit: int = 10) -> list[Entity]:
        """Return the most frequently mentioned entities across fragments."""
        counter: Counter[str] = Counter()
        typed: dict[str, Entity] = {}
        for frag in fragments:
            for entity in frag.entities:
                key = (entity.name or "").lower()
                if key:
                    counter[key] += 1
                    typed[key] = entity
        return [typed[name] for name, _ in counter.most_common(limit) if name in typed]
