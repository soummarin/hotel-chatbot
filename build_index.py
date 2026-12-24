"""CLI indexer for per-hotel ChromaDB knowledge collections."""

from __future__ import annotations

import argparse

from backend.config import get_settings
from backend.hotels import HotelRegistry
from backend.knowledge import HotelKnowledgeBase
from embeddings_config import get_embedding_function


def main() -> None:
    """Index documents for one hotel or all registered hotels."""
    parser = argparse.ArgumentParser(description="Index Hotel Chatbot knowledge documents.")
    parser.add_argument(
        "--hotel",
        type=str,
        default="all",
        help="Target hotel ID/slug, or 'all' (default: all).",
    )
    parser.add_argument(
        "--reset",
        action="store_true",
        help="Rebuild the target hotel collection(s) from scratch.",
    )
    args = parser.parse_args()

    settings = get_settings()
    registry = HotelRegistry(settings.hotels_dir)
    embedding = get_embedding_function(
        settings.embedding_model,
        settings.embedding_local_files_only,
        settings.embedding_device,
    )
    kb = HotelKnowledgeBase(
        registry=registry,
        settings=settings,
        embedding_provider=embedding,
        embedding_model_name=settings.embedding_model,
    )

    if args.hotel.lower() == "all":
        hotels = registry.list_hotels()
    else:
        hotels = [registry.get(args.hotel)]

    for hotel in hotels:
        count = kb.ingest_hotel(hotel.id, reset=args.reset)
        print(f"[{hotel.id}] Indexed {count} chunks.")


if __name__ == "__main__":
    main()
