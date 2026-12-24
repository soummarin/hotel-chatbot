"""CLI and programmatic RAG helper delegating to the multi-hotel ConciergeService."""

from __future__ import annotations

import argparse
from functools import lru_cache

from backend.config import get_settings
from backend.hotels import HotelRegistry
from backend.knowledge import HotelKnowledgeBase
from backend.llm import create_llm_provider
from backend.memory import SessionStore
from backend.models import ChatRequest, LanguageInput
from backend.rag import ConciergeService
from embeddings_config import get_embedding_function


@lru_cache(maxsize=1)
def get_default_concierge_service() -> ConciergeService:
    """Create and cache a singleton ConciergeService for CLI or script invocations."""
    settings = get_settings()
    registry = HotelRegistry(settings.hotels_dir)
    embedding = get_embedding_function(
        settings.embedding_model,
        settings.embedding_local_files_only,
        settings.embedding_device,
    )
    knowledge_base = HotelKnowledgeBase(
        registry=registry,
        settings=settings,
        embedding_provider=embedding,
        embedding_model_name=settings.embedding_model,
    )
    if settings.auto_index_on_startup:
        knowledge_base.ensure_all_indexed()
    memory = SessionStore(settings.sessions_db_path)
    llm = create_llm_provider(settings)
    return ConciergeService(
        registry=registry,
        knowledge_base=knowledge_base,
        memory=memory,
        llm=llm,
        settings=settings,
    )


def query_rag(
    query_text: str,
    hotel_id: str = "renaissance-tlemcen",
    language: LanguageInput = "auto",
    session_id: str | None = None,
) -> str:
    """Query the multi-hotel concierge service for one hotel and return the response string."""
    service = get_default_concierge_service()
    result = service.chat(
        ChatRequest(
            hotel_id=hotel_id,
            message=query_text,
            language=language,
            session_id=session_id,
        )
    )
    return result.response


def main() -> None:
    """Run an interactive single query from the command line."""
    parser = argparse.ArgumentParser(description="Query Hotel Chatbot multi-hotel RAG engine.")
    parser.add_argument("query_text", type=str, help="Guest question.")
    parser.add_argument(
        "--hotel",
        type=str,
        default="renaissance-tlemcen",
        help="Hotel ID or slug (default: renaissance-tlemcen).",
    )
    parser.add_argument(
        "--lang",
        type=str,
        default="auto",
        choices=["auto", "fr", "en", "ar"],
        help="Response language (default: auto).",
    )
    parser.add_argument("--session", type=str, default=None, help="Optional session ID.")
    args = parser.parse_args()

    service = get_default_concierge_service()
    result = service.chat(
        ChatRequest(
            hotel_id=args.hotel,
            message=args.query_text,
            language=args.lang,
            session_id=args.session,
        )
    )
    print(f"Hotel: {result.hotel_name} ({result.hotel_id})")
    print(f"Language: {result.language} | Session: {result.session_id}")
    print(f"Response:\n{result.response}")
    print("Sources:", [f"{s.source} (score={s.score})" for s in result.sources])
    print(f"Processing time: {result.processing_time:.3f}s")


if __name__ == "__main__":
    main()
