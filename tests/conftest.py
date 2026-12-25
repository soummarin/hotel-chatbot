"""Shared pytest fixtures for isolated multi-hotel backend testing."""

from __future__ import annotations

from pathlib import Path
import shutil

from fastapi.testclient import TestClient
import pytest

from backend.app import create_app
from backend.config import BASE_DIR, Settings
from backend.hotels import HotelRegistry
from backend.knowledge import HotelKnowledgeBase
from backend.llm import MockLLMProvider
from backend.memory import SessionStore
from backend.rag import ConciergeService
from embeddings_config import get_embedding_function


@pytest.fixture(scope="session")
def cached_embedding_provider():
    """Load the local multilingual embedding model once per test session."""
    return get_embedding_function(
        "sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2",
        local_files_only=True,
        device="cpu",
    )


@pytest.fixture()
def test_settings(tmp_path: Path) -> Settings:
    """Create isolated hotel configs, vector DB, and SQLite sessions in tmp_path."""
    hotels_copy = tmp_path / "hotels"
    shutil.copytree(BASE_DIR / "hotels", hotels_copy)
    return Settings(
        hotels_dir=hotels_copy,
        vector_db_dir=tmp_path / "vector_store",
        sessions_db_path=tmp_path / "data" / "sessions.db",
        embedding_model="sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2",
        embedding_local_files_only=True,
        llm_provider="mock",
        auto_index_on_startup=True,
    )


@pytest.fixture()
def registry(test_settings: Settings) -> HotelRegistry:
    return HotelRegistry(test_settings.hotels_dir)


@pytest.fixture()
def knowledge_base(
    registry: HotelRegistry,
    test_settings: Settings,
    cached_embedding_provider,
) -> HotelKnowledgeBase:
    kb = HotelKnowledgeBase(
        registry=registry,
        settings=test_settings,
        embedding_provider=cached_embedding_provider,
    )
    kb.ensure_all_indexed()
    return kb


@pytest.fixture()
def session_store(test_settings: Settings) -> SessionStore:
    return SessionStore(test_settings.sessions_db_path)


@pytest.fixture()
def mock_llm() -> MockLLMProvider:
    return MockLLMProvider()


@pytest.fixture()
def concierge_service(
    registry: HotelRegistry,
    knowledge_base: HotelKnowledgeBase,
    session_store: SessionStore,
    mock_llm: MockLLMProvider,
    test_settings: Settings,
) -> ConciergeService:
    return ConciergeService(
        registry=registry,
        knowledge_base=knowledge_base,
        memory=session_store,
        llm=mock_llm,
        settings=test_settings,
    )


@pytest.fixture()
def api_client(
    test_settings: Settings,
    cached_embedding_provider,
    mock_llm: MockLLMProvider,
):
    app = create_app(
        settings=test_settings,
        embedding_provider=cached_embedding_provider,
        llm_provider=mock_llm,
    )
    with TestClient(app) as client:
        yield client
