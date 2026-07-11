"""Base LLM client interface."""

from __future__ import annotations

from abc import ABC, abstractmethod


class BaseLLMClient(ABC):
    """Abstract LLM client for structured fragment analysis."""

    @abstractmethod
    async def analyze(self, prompt: str) -> str:
        """Return the raw text response from the LLM."""

    async def close(self) -> None:  # noqa: B027
        """Optional cleanup."""
        pass

    @property
    def name(self) -> str:
        return self.__class__.__name__
