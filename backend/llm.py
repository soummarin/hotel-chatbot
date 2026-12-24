"""Configurable LLM provider abstractions for Ollama and deterministic testing."""

from __future__ import annotations

import logging
from typing import Protocol

import httpx
from langchain_ollama import OllamaLLM

from backend.config import Settings

logger = logging.getLogger(__name__)


class LLMUnavailableError(RuntimeError):
    """Raised when the configured LLM backend cannot be reached or fails."""


class LLMProvider(Protocol):
    """Protocol for text-generation providers."""

    def generate(self, prompt: str) -> str:
        """Generate a concierge response for a formatted prompt."""

    def check_health(self) -> tuple[bool, bool]:
        """Return (provider_reachable, configured_model_available)."""


class OllamaProvider:
    """Ollama LLM provider configured via application settings."""

    def __init__(self, settings: Settings) -> None:
        self.base_url = settings.ollama_base_url.rstrip("/")
        self.model = settings.ollama_model
        self.timeout_seconds = settings.ollama_timeout_seconds
        self._llm = OllamaLLM(
            model=self.model,
            base_url=self.base_url,
            temperature=settings.llm_temperature,
        )

    def generate(self, prompt: str) -> str:
        """Invoke Ollama synchronously (call via asyncio.to_thread from async routes)."""
        try:
            response = self._llm.invoke(prompt)
            return str(response).strip()
        except Exception as exc:
            logger.warning("Ollama generation error: %s", exc)
            raise LLMUnavailableError(f"Ollama request failed: {exc}") from exc

    def check_health(self) -> tuple[bool, bool]:
        """Check whether Ollama server is reachable and whether model is pulled."""
        try:
            resp = httpx.get(f"{self.base_url}/api/tags", timeout=2.0)
            if resp.status_code != 200:
                return False, False
            data = resp.json()
            models = [m.get("name", "") for m in data.get("models", [])]
            target_prefix = self.model.split(":")[0]
            available = any(
                m == self.model or m.startswith(f"{self.model}") or m.split(":")[0] == target_prefix
                for m in models
            )
            return True, available
        except Exception:
            return False, False


class MockLLMProvider:
    """Deterministic LLM provider for automated testing without Ollama."""

    def __init__(self, canned_response: str | None = None) -> None:
        self.canned_response = canned_response
        self.calls: list[str] = []

    def generate(self, prompt: str) -> str:
        """Return deterministic grounded summary from prompt context."""
        self.calls.append(prompt)
        if self.canned_response is not None:
            return self.canned_response
        # Extract the first chunk from <hotel_knowledge> if present for grounded testing.
        start_tag = "<hotel_knowledge>"
        end_tag = "</hotel_knowledge>"
        if start_tag in prompt and end_tag in prompt:
            knowledge = prompt.split(start_tag, 1)[1].split(end_tag, 1)[0].strip()
            if knowledge and "NO_RELEVANT_DOCUMENTS" not in knowledge:
                first_line = next(
                    (
                        line.strip()
                        for line in knowledge.splitlines()
                        if line.strip() and not line.strip().startswith("[Source:")
                    ),
                    knowledge[:240],
                )
                return first_line
        return "Mock concierge response."

    def check_health(self) -> tuple[bool, bool]:
        """Report healthy for mock provider."""
        return True, True


def create_llm_provider(settings: Settings) -> LLMProvider:
    """Instantiate the configured LLM provider."""
    if settings.llm_provider == "mock":
        return MockLLMProvider()
    return OllamaProvider(settings)
