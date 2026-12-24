"""Main Multi-Hotel RAG Concierge orchestration service."""

from __future__ import annotations

import logging
import time

from backend.config import Settings
from backend.hotels import HotelRegistry
from backend.knowledge import HotelKnowledgeBase, RetrievedChunk
from backend.language import (
    build_booking_unavailable_message,
    build_degraded_rag_response,
    build_fallback_message,
    build_injection_refusal,
    resolve_response_language,
)
from backend.llm import LLMProvider, LLMUnavailableError
from backend.memory import SessionStore
from backend.models import ChatRequest, ChatResponse, HotelConfig, SessionMessage, SourceChunk, SupportedLanguage
from backend.prompts import (
    build_concierge_prompt,
    build_retrieval_queries,
    is_booking_or_availability_request,
    is_greeting_or_identity_query,
    is_prompt_injection,
)

logger = logging.getLogger(__name__)


class ConciergeService:
    """Coordinates tenant validation, retrieval, memory, language, and generation."""

    def __init__(
        self,
        registry: HotelRegistry,
        knowledge_base: HotelKnowledgeBase,
        memory: SessionStore,
        llm: LLMProvider,
        settings: Settings,
    ) -> None:
        self.registry = registry
        self.knowledge_base = knowledge_base
        self.memory = memory
        self.llm = llm
        self.settings = settings

    def _retrieve_with_context(
        self, hotel: HotelConfig, message: str, history: list[SessionMessage]
    ) -> list[RetrievedChunk]:
        """Run tenant-isolated retrieval across direct and follow-up queries."""
        queries = build_retrieval_queries(message, history)
        best_by_id: dict[str, RetrievedChunk] = {}

        for query in queries:
            chunks = self.knowledge_base.retrieve(
                hotel_id=hotel.id,
                query=query,
                k=self.settings.rag_top_k,
                score_threshold=self.settings.rag_relevance_threshold,
            )
            for chunk in chunks:
                prev = best_by_id.get(chunk.id)
                if prev is None or chunk.score > prev.score:
                    best_by_id[chunk.id] = chunk

        merged = sorted(best_by_id.values(), key=lambda c: c.score, reverse=True)
        return merged[: self.settings.rag_top_k]

    @staticmethod
    def _format_retrieved_context(chunks: list[RetrievedChunk]) -> str:
        if not chunks:
            return ""
        blocks: list[str] = []
        for chunk in chunks:
            page_info = f" (page {chunk.page + 1})" if chunk.page is not None else ""
            blocks.append(
                f"[Source: {chunk.source}{page_info} | score={chunk.score:.2f}]\n{chunk.text}"
            )
        return "\n\n---\n\n".join(blocks)

    @staticmethod
    def _to_source_chunks(chunks: list[RetrievedChunk]) -> list[SourceChunk]:
        return [
            SourceChunk(id=c.id, source=c.source, page=c.page, score=c.score)
            for c in chunks
        ]

    def chat(self, request: ChatRequest) -> ChatResponse:
        """Process one guest message for a validated hotel with memory & RAG."""
        start_time = time.perf_counter()

        hotel = self.registry.get(request.hotel_id)
        language: SupportedLanguage = resolve_response_language(
            request.language, request.message, hotel
        )
        session_id = self.memory.ensure_session(hotel.id, request.session_id)
        history = self.memory.get_history(
            hotel.id, session_id, limit=self.settings.max_history_messages
        )

        # Prompt-injection / cross-tenant override guard
        if is_prompt_injection(request.message):
            refusal = build_injection_refusal(hotel, language)
            self.memory.append_message(
                hotel.id, session_id, "user", request.message, language=language
            )
            self.memory.append_message(
                hotel.id, session_id, "assistant", refusal, language=language
            )
            return ChatResponse(
                hotel_id=hotel.id,
                hotel_name=hotel.name,
                session_id=session_id,
                language=language,
                response=refusal,
                sources=[],
                used_fallback=True,
                processing_time=round(time.perf_counter() - start_time, 3),
            )

        # Prevent fabricated booking confirmations or live room availability guesses
        if is_booking_or_availability_request(request.message):
            booking_refusal = build_booking_unavailable_message(hotel, language)
            self.memory.append_message(
                hotel.id, session_id, "user", request.message, language=language
            )
            self.memory.append_message(
                hotel.id, session_id, "assistant", booking_refusal, language=language
            )
            return ChatResponse(
                hotel_id=hotel.id,
                hotel_name=hotel.name,
                session_id=session_id,
                language=language,
                response=booking_refusal,
                sources=[],
                used_fallback=True,
                processing_time=round(time.perf_counter() - start_time, 3),
            )

        chunks = self._retrieve_with_context(hotel, request.message, history)
        source_chunks = self._to_source_chunks(chunks)

        # Prevent LLM hallucination when neither retrieved context nor basic identity/greeting applies
        used_fallback = False
        if not chunks and not is_greeting_or_identity_query(request.message):
            response_text = build_fallback_message(hotel, language)
            used_fallback = True
        else:
            retrieved_text = self._format_retrieved_context(chunks)
            prompt = build_concierge_prompt(
                hotel=hotel,
                language=language,
                guest_message=request.message,
                retrieved_chunks_text=retrieved_text,
                history=history,
            )
            try:
                response_text = self.llm.generate(prompt)
                if not response_text:
                    response_text = build_fallback_message(hotel, language)
                    used_fallback = True
            except LLMUnavailableError as exc:
                logger.warning("LLM unavailable for hotel %s: %s", hotel.id, exc)
                response_text = build_degraded_rag_response(
                    hotel, language, [c.text for c in chunks]
                )
                used_fallback = True

        self.memory.append_message(
            hotel.id, session_id, "user", request.message, language=language
        )
        self.memory.append_message(
            hotel.id,
            session_id,
            "assistant",
            response_text,
            language=language,
            sources=source_chunks,
        )

        return ChatResponse(
            hotel_id=hotel.id,
            hotel_name=hotel.name,
            session_id=session_id,
            language=language,
            response=response_text,
            sources=source_chunks,
            used_fallback=used_fallback,
            processing_time=round(time.perf_counter() - start_time, 3),
        )
