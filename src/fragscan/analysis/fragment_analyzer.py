# ruff: noqa: E501
"""Fragment analysis pipeline."""

from __future__ import annotations

import json
import re
from typing import Any, cast

from fragscan.config import settings
from fragscan.llm.base import BaseLLMClient
from fragscan.llm.mock_client import MockLLMClient
from fragscan.llm.openai_client import OpenAIClient
from fragscan.models import Entity, Fragment, FragmentDomain, RawItem, Trend

ANALYSIS_PROMPT_TEMPLATE = """You are an expert intelligence analyst specializing in open-source intelligence (OSINT) and strategic trend analysis.

The current super trend is: {trend_name}
Trend keywords: {trend_keywords}
Trend description: {trend_description}

Domain context: {domains}

Analyze the following information fragment and return a JSON object with the schema below.

Selection criteria for a "valuable intelligence fragment":
1. It contains a signal that is not obvious in mainstream reporting.
2. It links multiple actors, capabilities, or events in a non-trivial way.
3. It can act as a connector between other open-source facts.
4. It has implications for strategic decision-making, risk assessment, or opportunity identification.

Return a JSON object with these fields (no markdown formatting, just JSON):
{{
  "headline": "A concise, analyst-style headline (max 120 chars)",
  "summary": "A 2-3 sentence summary of the fragment",
  "why_selected": "Explain why this specific fragment was selected for analysis. What makes it a signal rather than noise?",
  "importance": "Explain why this fragment is important in the broader context of the super trend and global events.",
  "impact": "Explain the likely subsequent impact and influence. What could happen next? Who will be affected?",
  "entities": [
    {{"name": "Entity name", "entity_type": "company|government|military|person|technology|facility|organization|event", "aliases": []}}
  ],
  "capabilities": ["list of capabilities mentioned or implied"],
  "locations": ["list of locations mentioned"],
  "domains": ["economic", "military", "technology", "political", "social", "environmental"],
  "confidence_score": 0.0,
  "trend_relevance_score": 0.0
}}

Information fragment:

{content}
"""


class FragmentAnalyzer:
    """Analyzes raw items into structured intelligence fragments."""

    def __init__(self, llm_client: BaseLLMClient | None = None) -> None:
        self.llm = llm_client or self._create_default_llm_client()

    def _create_default_llm_client(self) -> BaseLLMClient:
        provider = settings.llm_provider.lower()
        if provider == "openai":
            return OpenAIClient()
        if provider == "deepseek":
            return OpenAIClient(
                api_key=settings.deepseek_api_key,
                base_url="https://api.deepseek.com",
                model=settings.deepseek_model,
            )
        if provider == "anthropic":
            # Anthropic can be added via a separate client class later
            raise NotImplementedError("Anthropic client not yet implemented; use openai or mock")
        return MockLLMClient()

    async def analyze(
        self,
        raw_item: RawItem,
        trends: list[Trend] | None = None,
    ) -> Fragment:
        """Analyze a raw item and produce a structured fragment."""
        trends = trends or []
        primary_trend = trends[0] if trends else None
        trend_name = primary_trend.name if primary_trend else "general intelligence"
        trend_keywords = ", ".join(primary_trend.keywords) if primary_trend else ""
        trend_description = primary_trend.description if primary_trend else ""
        domains = [d.value for d in (self._detect_source_domains(raw_item) or [])]

        prompt = ANALYSIS_PROMPT_TEMPLATE.format(
            trend_name=trend_name,
            trend_keywords=trend_keywords,
            trend_description=trend_description,
            domains=", ".join(domains) if domains else "not specified",
            content=raw_item.content,
        )

        response = await self.llm.analyze(prompt)
        parsed = self._parse_response(response)

        # Match trend IDs based on content and keywords
        matched_trend_ids = self._match_trends(raw_item.content, trends, parsed)

        entities = [Entity(**e) for e in parsed.get("entities", [])]
        domains_parsed = [
            d
            for d in parsed.get("domains", [])
            if d in ["economic", "military", "technology", "political", "social", "environmental"]
        ]
        from fragscan.models import FragmentDomain

        domains_enum = [FragmentDomain(d) for d in domains_parsed]
        if not domains_enum:
            domains_enum = self._detect_source_domains(raw_item) or [FragmentDomain.POLITICAL]

        return Fragment(
            raw_item_id=raw_item.id,
            source_id=raw_item.source_id,
            headline=parsed.get("headline", raw_item.title)[:120],
            summary=parsed.get("summary", raw_item.content[:250]),
            why_selected=parsed.get("why_selected", ""),
            importance=parsed.get("importance", ""),
            impact=parsed.get("impact", ""),
            entities=entities,
            capabilities=parsed.get("capabilities", []),
            locations=parsed.get("locations", []),
            domains=domains_enum,
            trend_ids=matched_trend_ids,
            confidence_score=float(parsed.get("confidence_score", 0.5)),
            trend_relevance_score=float(parsed.get("trend_relevance_score", 0.0)),
            published_at=raw_item.published_at,
            raw_metadata={"llm": self.llm.name, "prompt_length": len(prompt)},
        )

    def _detect_source_domains(self, raw_item: RawItem) -> list[FragmentDomain]:
        text = (raw_item.title + " " + raw_item.content).lower()
        domains = []
        if any(
            k in text
            for k in [
                "war",
                "military",
                "defense",
                "drone",
                "missile",
                "troop",
                "strike",
                "army",
                "navy",
                "air force",
                "attack",
            ]
        ):
            domains.append(FragmentDomain.MILITARY)
        if any(
            k in text
            for k in [
                "market",
                "stock",
                "investment",
                "revenue",
                "billion",
                "fund",
                "trade",
                "oil",
                "gas",
                "economy",
                "inflation",
                "gdp",
                "acquisition",
                "investment",
            ]
        ):
            domains.append(FragmentDomain.ECONOMIC)
        if any(
            k in text
            for k in [
                "ai",
                "llm",
                "model",
                "algorithm",
                "data",
                "automation",
                "machine learning",
                "compute",
                "gpu",
                "semiconductor",
                "chip",
            ]
        ):
            domains.append(FragmentDomain.TECHNOLOGY)
        if any(
            k in text
            for k in [
                "election",
                "policy",
                "sanction",
                "diplomatic",
                "government",
                "regulation",
                "legislation",
                "bilateral",
            ]
        ):
            domains.append(FragmentDomain.POLITICAL)
        return domains

    def _match_trends(self, content: str, trends: list[Trend], parsed: dict[str, Any]) -> list[str]:
        matched = []
        content_lower = content.lower()
        for trend in trends:
            for kw in trend.keywords:
                if kw.lower() in content_lower:
                    matched.append(trend.id)
                    break
        # Also include trend ids from parsed if they match
        for tid in parsed.get("trend_ids", []):
            if tid not in matched and any(t.id == tid for t in trends):
                matched.append(tid)
        return matched

    def _parse_response(self, response: str) -> dict[str, Any]:
        """Parse JSON from the LLM response, stripping markdown fences."""
        response = response.strip()
        if response.startswith("```json"):
            response = response[7:]
        if response.startswith("```"):
            response = response[3:]
        if response.endswith("```"):
            response = response[:-3]
        response = response.strip()

        # Try direct JSON parse
        try:
            return cast(dict[str, Any], json.loads(response))
        except json.JSONDecodeError:
            pass

        # Try to extract a JSON object via regex
        match = re.search(r"\{.*\}", response, re.DOTALL)
        if match:
            try:
                return cast(dict[str, Any], json.loads(match.group(0)))
            except json.JSONDecodeError:
                pass

        return {
            "headline": "Failed to parse LLM response",
            "summary": response[:500],
            "why_selected": "Parsing failed",
            "importance": "Parsing failed",
            "impact": "Parsing failed",
            "entities": [],
            "capabilities": [],
            "locations": [],
            "domains": [],
            "confidence_score": 0.0,
            "trend_relevance_score": 0.0,
        }

    async def close(self) -> None:
        await self.llm.close()
