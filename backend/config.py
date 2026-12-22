"""Centralized configuration for the Hotel Chatbot multi-hotel concierge backend."""

from __future__ import annotations

from functools import lru_cache
from pathlib import Path
from typing import Annotated, Literal

from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, NoDecode, SettingsConfigDict

# Project root derived deterministically from this file's location.
BASE_DIR: Path = Path(__file__).resolve().parent.parent


class Settings(BaseSettings):
    """Application settings loaded from environment variables or .env."""

    model_config = SettingsConfigDict(
        env_file=str(BASE_DIR / ".env"),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    app_name: str = "Hotel Chatbot — AI Concierge API"
    app_version: str = "2.0.0"

    # Paths (all resolved relative to BASE_DIR when relative values are provided)
    hotels_dir: Path = Field(default=BASE_DIR / "hotels")
    vector_db_dir: Path = Field(default=BASE_DIR / "vector_store")
    sessions_db_path: Path = Field(default=BASE_DIR / "data" / "sessions.db")

    # Embeddings
    embedding_model: str = Field(
        default="sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2"
    )
    embedding_device: str = Field(default="cpu")
    embedding_local_files_only: bool = Field(default=False)

    # LLM Provider
    llm_provider: Literal["ollama", "mock"] = Field(default="ollama")
    ollama_base_url: str = Field(default="http://localhost:11434")
    ollama_model: str = Field(default="gemma3:1b")
    llm_temperature: float = Field(default=0.1, ge=0.0, le=1.0)
    ollama_timeout_seconds: float = Field(default=45.0, ge=1.0, le=300.0)

    # Retrieval & Chunking
    rag_top_k: int = Field(default=5, ge=1, le=20)
    rag_relevance_threshold: float = Field(default=0.24, ge=0.0, le=1.0)
    chunk_size: int = Field(default=600, ge=150, le=2000)
    chunk_overlap: int = Field(default=100, ge=0, le=500)

    # Conversational Memory
    max_history_messages: int = Field(default=8, ge=0, le=50)

    # API & Security
    cors_origins: Annotated[list[str], NoDecode] = Field(
        default_factory=lambda: [
            "http://localhost:5173",
            "http://127.0.0.1:5173",
            "http://localhost:4173",
            "http://127.0.0.1:4173",
        ]
    )
    max_message_length: int = Field(default=2000, ge=50, le=10000)
    auto_index_on_startup: bool = Field(default=True)

    # Document management & rate limiting
    enable_document_management: bool = Field(default=False)
    admin_api_token: str | None = Field(default=None)
    chat_rate_limit_requests: int = Field(default=30, ge=0, le=10000)
    chat_rate_limit_window_seconds: int = Field(default=60, ge=1, le=3600)

    @field_validator("hotels_dir", "vector_db_dir", "sessions_db_path", mode="before")
    @classmethod
    def _resolve_path(cls, value: str | Path) -> Path:
        path = Path(value)
        return path if path.is_absolute() else (BASE_DIR / path).resolve()

    @field_validator("cors_origins", mode="before")
    @classmethod
    def _parse_cors_origins(cls, value: str | list[str]) -> list[str]:
        if isinstance(value, str):
            return [origin.strip() for origin in value.split(",") if origin.strip()]
        return value


@lru_cache
def get_settings() -> Settings:
    """Return cached settings singleton."""
    return Settings()
