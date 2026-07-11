"""OpenAI-compatible LLM client."""

from __future__ import annotations

from typing import Any

import httpx

from fragscan.config import settings
from fragscan.llm.base import BaseLLMClient


class OpenAIClient(BaseLLMClient):
    """Generic OpenAI-compatible chat client."""

    def __init__(
        self,
        api_key: str | None = None,
        base_url: str | None = None,
        model: str | None = None,
        timeout: float = 120.0,
    ) -> None:
        self.api_key = api_key or settings.openai_api_key
        if not self.api_key:
            raise ValueError("OpenAI API key is required")
        self.base_url = (base_url or settings.openai_base_url or "https://api.openai.com").rstrip(
            "/"
        )
        self.model = model or settings.openai_model
        self.timeout = timeout
        self.client = httpx.AsyncClient(timeout=timeout)

    async def analyze(self, prompt: str) -> str:
        payload = {
            "model": self.model,
            "messages": [
                {"role": "system", "content": "You are an expert intelligence analyst."},
                {"role": "user", "content": prompt},
            ],
            "temperature": 0.2,
            "max_tokens": 4000,
        }
        headers = {
            "Authorization": f"Bearer {self.api_key}",
            "Content-Type": "application/json",
        }
        response = await self.client.post(
            f"{self.base_url}/v1/chat/completions",
            headers=headers,
            json=payload,
        )
        response.raise_for_status()
        data: dict[str, Any] = response.json()
        return str(data["choices"][0]["message"]["content"])

    async def close(self) -> None:
        await self.client.aclose()

    @property
    def name(self) -> str:
        return f"OpenAIClient({self.model})"
