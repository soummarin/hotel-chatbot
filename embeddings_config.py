"""Configurable multilingual embedding model factory."""

from __future__ import annotations

from functools import lru_cache
import logging

from langchain_huggingface import HuggingFaceEmbeddings

from backend.config import get_settings

logger = logging.getLogger(__name__)

# Known embedding dimensions for reference across supported models
KNOWN_EMBEDDING_DIMS: dict[str, int] = {
    "sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2": 384,
    "sentence-transformers/paraphrase-multilingual-mpnet-base-v2": 768,
    "sentence-transformers/all-mpnet-base-v2": 768,
    "BAAI/bge-m3": 1024,
}


@lru_cache(maxsize=4)
def build_embedding_function(
    model_name: str,
    local_files_only: bool = False,
    device: str = "cpu",
) -> HuggingFaceEmbeddings:
    """Create and cache a normalized HuggingFaceEmbeddings instance."""
    logger.info(
        "Loading embedding model: %s (device=%s, local_only=%s)",
        model_name,
        device,
        local_files_only,
    )
    model_kwargs: dict[str, object] = {}
    if device and device != "auto":
        model_kwargs["device"] = device
    if local_files_only:
        model_kwargs["local_files_only"] = True
    return HuggingFaceEmbeddings(
        model_name=model_name,
        model_kwargs=model_kwargs,
        encode_kwargs={"normalize_embeddings": True},
    )


def get_embedding_function(
    model_name: str | None = None,
    local_files_only: bool | None = None,
    device: str | None = None,
) -> HuggingFaceEmbeddings:
    """Return configured multilingual embedding function (cached)."""
    settings = get_settings()
    resolved_model = model_name or settings.embedding_model
    resolved_local = (
        settings.embedding_local_files_only
        if local_files_only is None
        else local_files_only
    )
    resolved_device = device or settings.embedding_device
    try:
        return build_embedding_function(resolved_model, resolved_local, resolved_device)
    except Exception:
        if not resolved_local:
            return build_embedding_function(resolved_model, True, resolved_device)
        raise
