"""Optional live-Ollama RAG evaluation tests (skipped automatically if Ollama is offline)."""

from __future__ import annotations

import pytest

from backend.config import get_settings
from backend.llm import OllamaProvider
from rag_engine import query_rag


def _ollama_ready() -> bool:
    reachable, model_ok = OllamaProvider(get_settings()).check_health()
    return reachable and model_ok


pytestmark = pytest.mark.skipif(
    not _ollama_ready(),
    reason="Live Ollama server with configured model is not running locally.",
)


def test_live_renaissance_pets_policy() -> None:
    resp = query_rag(
        "Les animaux de compagnie sont-ils autorisés ?",
        hotel_id="renaissance-tlemcen",
        language="fr",
    )
    lower = resp.lower()
    assert "non" in lower or "pas" in lower or "interdit" in lower or "autoris" in lower


def test_live_renaissance_checkin() -> None:
    resp = query_rag(
        "À quelle heure puis-je m'enregistrer ?",
        hotel_id="renaissance-tlemcen",
        language="fr",
    )
    assert "15" in resp
