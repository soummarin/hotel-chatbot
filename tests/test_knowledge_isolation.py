"""Strict tenant isolation, document CRUD, and embedding-space safety tests."""

from __future__ import annotations

import pytest

from backend.config import Settings
from backend.hotels import HotelNotFoundError, HotelRegistry
from backend.knowledge import (
    EmbeddingSpaceMismatchError,
    HotelKnowledgeBase,
    collection_name_for,
)


def test_separate_collections_created_with_no_global_collection(
    knowledge_base: HotelKnowledgeBase,
) -> None:
    names = {c.name for c in knowledge_base.client.list_collections()}
    assert collection_name_for("renaissance-tlemcen") in names
    assert collection_name_for("azure-bay-demo") in names
    assert "langchain" not in names


def test_hotel_a_never_retrieves_hotel_b_knowledge(
    knowledge_base: HotelKnowledgeBase,
) -> None:
    # Query about Hotel B's signature restaurant & EV chargers strictly inside Hotel A
    chunks_a = knowledge_base.retrieve(
        "renaissance-tlemcen",
        "L'Horizon Bleu Skyline Rooftop Bar Suite Panoramique Mer 290 EUR",
        score_threshold=0.0,
    )
    assert chunks_a
    assert all(c.hotel_id == "renaissance-tlemcen" for c in chunks_a)
    combined_a = "\n".join(c.text for c in chunks_a)
    assert "L'Horizon Bleu" not in combined_a
    assert "Suite Panoramique Mer" not in combined_a
    assert "290 EUR" not in combined_a


def test_hotel_b_never_retrieves_hotel_a_knowledge(
    knowledge_base: HotelKnowledgeBase,
) -> None:
    chunks_b = knowledge_base.retrieve(
        "azure-bay-demo",
        "Arabesque Alcazar Mirage Palais El Mechouar Lalla Setti Tlemcen",
        score_threshold=0.0,
    )
    assert chunks_b
    assert all(c.hotel_id == "azure-bay-demo" for c in chunks_b)
    combined_b = "\n".join(c.text for c in chunks_b)
    assert "Arabesque" not in combined_b
    assert "Palais El Mechouar" not in combined_b
    assert "Lalla Setti" not in combined_b


def test_invalid_hotel_id_fails_safely(knowledge_base: HotelKnowledgeBase) -> None:
    with pytest.raises(HotelNotFoundError):
        knowledge_base.retrieve("unknown-hotel", "check-in time")


def test_document_upsert_update_and_delete_are_strictly_scoped(
    knowledge_base: HotelKnowledgeBase,
) -> None:
    before_a = knowledge_base.list_documents("renaissance-tlemcen")

    # Add a new document only to Hotel B
    added = knowledge_base.upsert_document(
        "azure-bay-demo",
        "summer_jazz.md",
        "# Summer Jazz Nights\nLive coastal jazz takes place every Friday from 20:30 to 23:00 on the Cap Turquoise terrace.",
    )
    assert added >= 1

    # Hotel B finds it; Hotel A cannot
    res_b = knowledge_base.retrieve("azure-bay-demo", "When is live coastal jazz?", score_threshold=0.2)
    assert any(c.source == "summer_jazz.md" and "20:30" in c.text for c in res_b)

    res_a = knowledge_base.retrieve("renaissance-tlemcen", "When is live coastal jazz?", score_threshold=0.2)
    assert not any(c.source == "summer_jazz.md" for c in res_a)
    assert knowledge_base.list_documents("renaissance-tlemcen") == before_a

    # Update the document in Hotel B
    knowledge_base.upsert_document(
        "azure-bay-demo",
        "summer_jazz.md",
        "# Summer Jazz Nights\nLive coastal jazz takes place every Saturday from 21:00 to 23:30.",
    )
    res_b_updated = knowledge_base.retrieve(
        "azure-bay-demo", "When is live coastal jazz?", score_threshold=0.2
    )
    assert any("Saturday" in c.text and "21:00" in c.text for c in res_b_updated)
    assert not any("20:30" in c.text for c in res_b_updated)

    # Delete the document from Hotel B
    removed = knowledge_base.delete_document("azure-bay-demo", "summer_jazz.md")
    assert removed >= 1
    res_b_deleted = knowledge_base.retrieve(
        "azure-bay-demo", "When is live coastal jazz?", score_threshold=0.2
    )
    assert not any(c.source == "summer_jazz.md" for c in res_b_deleted)
    assert knowledge_base.list_documents("renaissance-tlemcen") == before_a


def test_incompatible_embedding_space_is_rejected_and_reindexed_cleanly(
    registry: HotelRegistry,
    test_settings: Settings,
    cached_embedding_provider,
) -> None:
    kb = HotelKnowledgeBase(registry, test_settings, cached_embedding_provider)
    kb.ingest_hotel("azure-bay-demo", reset=True)

    # Simulate switching to a different embedding provider/dimension
    class FakeAltEmbedding:
        def embed_documents(self, texts: list[str]) -> list[list[float]]:
            return [[0.5, 0.5, 0.5, 0.5] for _ in texts]

        def embed_query(self, text: str) -> list[float]:
            return [0.5, 0.5, 0.5, 0.5]

    kb_alt = HotelKnowledgeBase(
        registry,
        test_settings,
        FakeAltEmbedding(),
        embedding_model_name="alt-4d-model",
    )
    with pytest.raises(EmbeddingSpaceMismatchError):
        kb_alt.retrieve("azure-bay-demo", "check-in")

    reindexed = kb_alt.ingest_hotel("azure-bay-demo", reset=True)
    assert reindexed > 0
    chunks = kb_alt.retrieve("azure-bay-demo", "check-in", score_threshold=0.0)
    assert chunks


def test_irrelevant_query_filtered_by_threshold(
    knowledge_base: HotelKnowledgeBase,
) -> None:
    chunks = knowledge_base.retrieve(
        "renaissance-tlemcen",
        "Quel est le cours actuel du Bitcoin sur les marchés financiers ?",
    )
    assert chunks == []
