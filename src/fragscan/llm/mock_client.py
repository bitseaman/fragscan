# ruff: noqa: E501
"""Mock LLM client for testing and demo without API keys."""

from __future__ import annotations

import json
import re
from typing import Any

from fragscan.llm.base import BaseLLMClient


class MockLLMClient(BaseLLMClient):
    """A deterministic LLM client that uses rule-based extraction.

    It is used for testing and early development when no API key is available.
    It does not perform true reasoning, but it produces a structured response
    in the expected JSON schema and extracts surface-level signals from the text.
    """

    def __init__(self, seed: str = "mock") -> None:
        self.seed = seed

    async def analyze(self, prompt: str) -> str:
        """Return a structured JSON string based on the input text."""
        # Extract the article content from the prompt after the marker.
        marker = "Information fragment:\n\n"
        idx = prompt.find(marker)
        text = prompt[idx + len(marker) :].strip() if idx != -1 else prompt[-2000:]

        paragraphs = [p.strip() for p in text.split("\n") if p.strip()]
        headline = paragraphs[0][:120] if paragraphs else "Intelligence Fragment"
        # Summary from the first substantial paragraph that is not a byline/date
        summary = self._first_substantive_paragraph(paragraphs) or text[:250]
        if len(summary) > 250:
            summary = summary[:250].rsplit(" ", 1)[0] + "..."

        entities = self._extract_entities(text)
        domains = self._detect_domains(text)
        capabilities = self._detect_capabilities(text)
        locations = self._detect_locations(text)
        trend_relevance = self._trend_relevance(text)
        why, importance, impact = self._generate_narratives(text, domains, capabilities)

        result = {
            "headline": headline,
            "summary": summary,
            "why_selected": why,
            "importance": importance,
            "impact": impact,
            "entities": entities,
            "capabilities": capabilities[:5],
            "locations": locations,
            "domains": domains,
            "trend_ids": [],
            "confidence_score": 0.55,
            "trend_relevance_score": trend_relevance,
        }
        return json.dumps(result, ensure_ascii=False, indent=2)

    def _first_substantive_paragraph(self, paragraphs: list[str]) -> str:
        for p in paragraphs[1:]:
            if len(p) > 60 and not re.match(r"^\d{4}年|\d{1,2}月|\d{1,2}日", p):
                return p
        return paragraphs[0] if paragraphs else ""

    def _extract_entities(self, text: str) -> list[dict[str, Any]]:
        # English capitalized phrases
        for pattern in [
            r"([A-Z][a-zA-Z]+(?: [A-Z][a-zA-Z]+){1,4})",
            r"([A-Z][a-zA-Z]+(?:'[A-Z][a-zA-Z]+)?)",
        ]:
            matches = re.findall(pattern, text)
            break
        # Chinese named entities (simple heuristic)
        chinese_orgs = re.findall(
            r"(《[^》]+》|World View|Ondas|Palantir|USSOCOM|CENTCOM|Maxar|NOAA|NASA|CSIS|Intelligence Online|Project Aether|SkyWeaver|Warp Speed|AI Flight Director)",
            text,
        )
        all_names = list(matches) + [c for c in chinese_orgs if c]

        seen = set()
        entities = []
        stopwords = {
            "the",
            "this",
            "that",
            "these",
            "those",
            "what",
            "which",
            "how",
            "why",
            "who",
            "iran",
            "us",
            "ai",
            "llm",
            "artificial",
            "intelligence",
            "domain",
            "analyze",
            "json",
            "headline",
            "summary",
            "importance",
            "impact",
            "entities",
            "capabilities",
            "locations",
            "domains",
            "confidence",
            "relevance",
        }
        for name in all_names:
            clean = name.strip()
            if len(clean) < 3:
                continue
            key = clean.lower()
            if key in stopwords or key in seen:
                continue
            seen.add(key)
            entity_type = "company"
            if clean in {
                "Iran",
                "United States",
                "China",
                "Russia",
                "Israel",
                "Australia",
                "美国",
                "中国",
                "俄罗斯",
                "以色列",
                "澳大利亚",
            }:
                entity_type = "government"
            elif any(k in clean for k in ["Force", "Command", "Military", "司令部", "军队"]):
                entity_type = "military"
            elif any(
                k in clean
                for k in ["Intelligence", "Department", "Agency", "Center", "研究所", "研究院"]
            ):
                entity_type = "organization"
            elif any(
                k in clean for k in ["System", "Technology", "Platform", "Project", "Model", "AI"]
            ):
                entity_type = "technology"
            entities.append({"name": clean, "entity_type": entity_type, "aliases": []})
            if len(entities) >= 6:
                break
        return entities

    def _detect_domains(self, text: str) -> list[str]:
        t = text.lower()
        domains = []
        if any(
            k in t
            for k in [
                "war",
                "military",
                "defense",
                "aircraft",
                "balloon",
                "missile",
                "strike",
                "troop",
                "drone",
                "isr",
                "reconnaissance",
                "surveillance",
                "army",
                "navy",
                "combat",
                "战役",
            ]
        ):
            domains.append("military")
        if any(
            k in t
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
                "million",
                "融资",
                "收购",
                "市场",
                "投资",
                "经济",
                "收入",
            ]
        ):
            domains.append("economic")
        if any(
            k in t
            for k in [
                "ai",
                "llm",
                "model",
                "algorithm",
                "data",
                "automation",
                "machine learning",
                "deep learning",
                "compute",
                "gpu",
                "semiconductor",
                "chip",
                "edge computing",
                "人工智能",
                "大模型",
                "算法",
                "数据",
            ]
        ):
            domains.append("technology")
        if any(
            k in t
            for k in [
                "election",
                "policy",
                "sanction",
                "diplomatic",
                "government",
                "regulation",
                "legislation",
                "bilateral",
                "negotiation",
                "政策",
                "外交",
                "立法",
                "选举",
                "制裁",
            ]
        ):
            domains.append("political")
        if not domains:
            domains.append("political")
        return domains

    def _detect_capabilities(self, text: str) -> list[str]:
        t = text.lower()
        caps = []
        if "surveillance" in t or "reconnaissance" in t or "监视" in t or "侦察" in t:
            caps.append("persistent surveillance")
        if "ai" in t or "artificial intelligence" in t or "人工智能" in t:
            caps.append("ai-enabled analysis")
        if "data" in t or "fusion" in t or "数据" in t:
            caps.append("data fusion")
        if "balloon" in t or "stratollite" in t or "气球" in t or "平流层" in t:
            caps.append("stratospheric platform")
        if "sigint" in t or "electronic" in t or "signal" in t or "信号" in t:
            caps.append("signals intelligence")
        if (
            "change detection" in t
            or "pattern recognition" in t
            or "变化检测" in t
            or "模式识别" in t
        ):
            caps.append("change detection")
        return caps

    def _detect_locations(self, text: str) -> list[str]:
        t = text.lower()
        locations = []
        for place in [
            "Iran",
            "Middle East",
            "Hormuz",
            "印太",
            "Indo-Pacific",
            "Australia",
            "南海",
            "South China Sea",
            "Taiwan",
            "US",
            "China",
            "Middle East",
            "Gulf",
            "Persian Gulf",
            "Hawaii",
            "Japan",
            "Korea",
            "Israel",
        ]:
            if place.lower() in t:
                locations.append(place)
        return list(set(locations))[:5]

    def _trend_relevance(self, text: str) -> float:
        t = text.lower()
        if (
            "ai" in t
            or "artificial intelligence" in t
            or "人工智能" in t
            or "llm" in t
            or "大模型" in t
        ):
            return 0.85
        if "data" in t and "algorithm" in t:
            return 0.6
        if "balloon" in t or "stratollite" in t:
            return 0.5
        return 0.4

    def _generate_narratives(
        self, text: str, domains: list[str], capabilities: list[str]
    ) -> tuple[str, str, str]:
        why = "This fragment connects a non-obvious actor or capability with a strategic shift, filling a gap left by official narratives."
        importance = "It reveals a recombination of actors, capabilities, or markets that can alter how the strategic space is contested."
        impact = "If the trajectory continues, it may affect procurement, deployment patterns, and regional deterrence calculations."

        t = text.lower()
        if "balloon" in t or "stratollite" in t or "平流层" in t:
            why = "The fragment links a commercial high-altitude platform to a military ISR architecture via an anonymous source, a classic intelligence fragment that official channels do not acknowledge."
            importance = "It exposes a gap-filling surveillance capability—persistent, low-cost, hard to predict—that sits between satellites and drones, changing target detection and change-detection workflows."
            impact = "Wider adoption could compress the kill chain, shift investment toward stratospheric platforms, and force adversaries to adopt continuous emissions-control discipline."
        elif "ai" in t or "人工智能" in t:
            why = "The fragment points to an AI-driven acceleration of an existing workflow or market, often before it appears in formal policy or earnings."
            importance = "AI is the current super trend; early signals about where it is being applied at scale can anticipate competitive or strategic shifts."
            impact = "Follow-on effects may include new procurement priorities, platform consolidation, and altered labor or operational requirements in the affected domain."
        elif "acquisition" in t or "investment" in t or "收购" in t or "投资" in t:
            why = "Financial or corporate restructuring can be a leading indicator of technology transfer or military adoption."
            importance = "Capital allocation reveals which capabilities are being prioritized and by whom, before operational announcements."
            impact = "The acquired technology may be scaled into a larger platform or integrated into a defense program, creating downstream dependencies."

        return why, importance, impact

    @property
    def name(self) -> str:
        return "MockLLMClient"
