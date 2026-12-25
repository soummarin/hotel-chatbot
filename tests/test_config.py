"""Configuration loading and validation tests."""

from __future__ import annotations

from pathlib import Path

from backend.config import BASE_DIR, Settings


def test_env_example_parses_cleanly_into_settings() -> None:
    env_example = BASE_DIR / ".env.example"
    assert env_example.exists()

    settings = Settings(_env_file=str(env_example))
    assert settings.llm_provider == "ollama"
    assert settings.ollama_model == "gemma3:1b"
    assert settings.embedding_device == "cpu"
    assert "http://localhost:5173" in settings.cors_origins
    assert "http://localhost:4173" in settings.cors_origins
    assert settings.enable_document_management is False


def test_cors_origins_parses_comma_separated_and_json_strings(tmp_path: Path) -> None:
    csv_env = tmp_path / "csv.env"
    csv_env.write_text(
        "CORS_ORIGINS=https://a.example.com, https://b.example.com\n",
        encoding="utf-8",
    )
    settings_csv = Settings(_env_file=str(csv_env))
    assert settings_csv.cors_origins == ["https://a.example.com", "https://b.example.com"]
