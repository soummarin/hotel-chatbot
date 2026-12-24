"""FastAPI application factory with lifespan initialization and tenant-safe routes."""

from __future__ import annotations

import asyncio
from contextlib import asynccontextmanager
import logging
from typing import AsyncIterator

from fastapi import Depends, FastAPI, HTTPException, Request, status
from fastapi.middleware.cors import CORSMiddleware

from backend.config import Settings, get_settings
from backend.hotels import HotelNotFoundError, HotelRegistry
from backend.knowledge import (
    EmbeddingProvider,
    EmbeddingSpaceMismatchError,
    HotelKnowledgeBase,
    TenantIsolationError,
)
from backend.llm import LLMProvider, create_llm_provider
from backend.memory import SessionHotelMismatchError, SessionStore
from backend.models import (
    ChatRequest,
    ChatResponse,
    DocumentsListResponse,
    DocumentUpsertRequest,
    HealthResponse,
    HotelConfig,
    HotelSummary,
    SessionHistoryResponse,
)
from backend.rag import ConciergeService
from backend.security import (
    SlidingWindowRateLimiter,
    require_chat_rate_limit,
    require_document_admin,
)
from embeddings_config import get_embedding_function

logger = logging.getLogger(__name__)


def create_app(
    settings: Settings | None = None,
    embedding_provider: EmbeddingProvider | None = None,
    llm_provider: LLMProvider | None = None,
) -> FastAPI:
    """Create and configure the FastAPI application with shared lifespan state."""
    resolved_settings = settings or get_settings()

    @asynccontextmanager
    async def lifespan(app_instance: FastAPI) -> AsyncIterator[None]:
        logger.info("Initializing Hotel Chatbot Concierge services...")
        registry = HotelRegistry(resolved_settings.hotels_dir)
        emb = embedding_provider or await asyncio.to_thread(
            get_embedding_function,
            resolved_settings.embedding_model,
            resolved_settings.embedding_local_files_only,
            resolved_settings.embedding_device,
        )
        knowledge_base = HotelKnowledgeBase(
            registry=registry,
            settings=resolved_settings,
            embedding_provider=emb,
            embedding_model_name=resolved_settings.embedding_model,
        )
        if resolved_settings.auto_index_on_startup:
            await asyncio.to_thread(knowledge_base.ensure_all_indexed)

        memory = SessionStore(resolved_settings.sessions_db_path)
        llm = llm_provider or create_llm_provider(resolved_settings)
        concierge = ConciergeService(
            registry=registry,
            knowledge_base=knowledge_base,
            memory=memory,
            llm=llm,
            settings=resolved_settings,
        )
        chat_rate_limiter = SlidingWindowRateLimiter(
            max_requests=resolved_settings.chat_rate_limit_requests,
            window_seconds=resolved_settings.chat_rate_limit_window_seconds,
        )

        app_instance.state.settings = resolved_settings
        app_instance.state.registry = registry
        app_instance.state.knowledge_base = knowledge_base
        app_instance.state.memory = memory
        app_instance.state.llm = llm
        app_instance.state.concierge = concierge
        app_instance.state.chat_rate_limiter = chat_rate_limiter
        logger.info("Hotel Chatbot Concierge ready (%d hotels loaded).", len(registry.list_hotels()))
        yield

    app = FastAPI(
        title=resolved_settings.app_name,
        version=resolved_settings.app_version,
        lifespan=lifespan,
    )

    app.add_middleware(
        CORSMiddleware,
        allow_origins=resolved_settings.cors_origins,
        allow_credentials=False,
        allow_methods=["GET", "POST", "DELETE", "OPTIONS"],
        allow_headers=["Content-Type", "Accept", "Authorization", "X-Admin-Token"],
    )

    @app.get("/api/health", response_model=HealthResponse)
    @app.get("/health", response_model=HealthResponse, include_in_schema=False)
    async def health_check(request: Request) -> HealthResponse:
        registry: HotelRegistry = request.app.state.registry
        llm: LLMProvider = request.app.state.llm
        kb: HotelKnowledgeBase = request.app.state.knowledge_base
        cfg: Settings = request.app.state.settings

        ollama_ok, model_ok = await asyncio.to_thread(llm.check_health)
        vector_ok = False
        try:
            await asyncio.to_thread(kb.client.list_collections)
            vector_ok = True
        except Exception:
            vector_ok = False

        overall = "ok" if (vector_ok and ollama_ok and model_ok) else "degraded"
        return HealthResponse(
            status=overall,
            hotels_loaded=len(registry.list_hotels()),
            embedding_model=cfg.embedding_model,
            llm_provider=cfg.llm_provider,
            ollama_reachable=ollama_ok,
            ollama_model=cfg.ollama_model,
            ollama_model_available=model_ok,
            vector_store_ready=vector_ok,
        )

    @app.get("/api/hotels", response_model=list[HotelSummary])
    async def list_hotels(request: Request) -> list[HotelSummary]:
        registry: HotelRegistry = request.app.state.registry
        return registry.list_summaries()

    @app.get("/api/hotels/{hotel_identifier}", response_model=HotelConfig)
    async def get_hotel(hotel_identifier: str, request: Request) -> HotelConfig:
        registry: HotelRegistry = request.app.state.registry
        try:
            return registry.get(hotel_identifier)
        except HotelNotFoundError as exc:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Requested hotel was not found.",
            ) from exc

    async def _run_chat(payload: ChatRequest, request: Request) -> ChatResponse:
        cfg: Settings = request.app.state.settings
        if len(payload.message) > cfg.max_message_length:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail="Message exceeds maximum allowed length.",
            )
        concierge: ConciergeService = request.app.state.concierge
        try:
            return await asyncio.to_thread(concierge.chat, payload)
        except HotelNotFoundError as exc:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Requested hotel was not found.",
            ) from exc
        except SessionHotelMismatchError as exc:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Session identifier belongs to another hotel.",
            ) from exc
        except (EmbeddingSpaceMismatchError, TenantIsolationError) as exc:
            logger.error("Knowledge isolation/index error: %s", exc)
            raise HTTPException(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                detail="Hotel knowledge index requires synchronization.",
            ) from exc
        except Exception as exc:
            logger.exception("Unhandled error during chat processing: %s", exc)
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail="Unable to process chat request right now.",
            ) from exc

    @app.post(
        "/api/chat",
        response_model=ChatResponse,
        dependencies=[Depends(require_chat_rate_limit)],
    )
    async def chat_endpoint(payload: ChatRequest, request: Request) -> ChatResponse:
        return await _run_chat(payload, request)

    @app.post(
        "/api/hotels/{hotel_identifier}/chat",
        response_model=ChatResponse,
        dependencies=[Depends(require_chat_rate_limit)],
    )
    async def scoped_chat_endpoint(
        hotel_identifier: str, payload: ChatRequest, request: Request
    ) -> ChatResponse:
        if payload.hotel_id.lower() != hotel_identifier.strip().lower():
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Path hotel identifier does not match payload hotel_id.",
            )
        return await _run_chat(payload, request)

    @app.get(
        "/api/hotels/{hotel_identifier}/sessions/{session_id}",
        response_model=SessionHistoryResponse,
    )
    async def get_session_history(
        hotel_identifier: str, session_id: str, request: Request
    ) -> SessionHistoryResponse:
        registry: HotelRegistry = request.app.state.registry
        memory: SessionStore = request.app.state.memory
        try:
            hotel = registry.get(hotel_identifier)
            messages = await asyncio.to_thread(memory.get_history, hotel.id, session_id)
            return SessionHistoryResponse(
                hotel_id=hotel.id,
                session_id=session_id,
                messages=messages,
            )
        except HotelNotFoundError as exc:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Requested hotel was not found.",
            ) from exc
        except SessionHotelMismatchError as exc:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Session identifier belongs to another hotel.",
            ) from exc

    @app.delete("/api/hotels/{hotel_identifier}/sessions/{session_id}")
    async def delete_session_history(
        hotel_identifier: str, session_id: str, request: Request
    ) -> dict[str, bool]:
        registry: HotelRegistry = request.app.state.registry
        memory: SessionStore = request.app.state.memory
        try:
            hotel = registry.get(hotel_identifier)
            deleted = await asyncio.to_thread(memory.clear_session, hotel.id, session_id)
            return {"deleted": deleted}
        except HotelNotFoundError as exc:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Requested hotel was not found.",
            ) from exc
        except SessionHotelMismatchError as exc:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Session identifier belongs to another hotel.",
            ) from exc

    @app.get(
        "/api/hotels/{hotel_identifier}/documents",
        response_model=DocumentsListResponse,
        dependencies=[Depends(require_document_admin)],
    )
    async def list_hotel_documents(
        hotel_identifier: str, request: Request
    ) -> DocumentsListResponse:
        registry: HotelRegistry = request.app.state.registry
        kb: HotelKnowledgeBase = request.app.state.knowledge_base
        try:
            hotel = registry.get(hotel_identifier)
            docs = await asyncio.to_thread(kb.list_documents, hotel.id)
            from backend.knowledge import collection_name_for

            return DocumentsListResponse(
                hotel_id=hotel.id,
                collection_name=collection_name_for(hotel.id),
                embedding_model=kb.embedding_model_name,
                documents=docs,
            )
        except HotelNotFoundError as exc:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Requested hotel was not found.",
            ) from exc

    @app.post(
        "/api/hotels/{hotel_identifier}/documents",
        status_code=status.HTTP_201_CREATED,
        dependencies=[Depends(require_document_admin)],
    )
    async def upsert_hotel_document(
        hotel_identifier: str, payload: DocumentUpsertRequest, request: Request
    ) -> dict[str, str | int]:
        registry: HotelRegistry = request.app.state.registry
        kb: HotelKnowledgeBase = request.app.state.knowledge_base
        try:
            hotel = registry.get(hotel_identifier)
            chunks_added = await asyncio.to_thread(
                kb.upsert_document, hotel.id, payload.filename, payload.content
            )
            return {
                "hotel_id": hotel.id,
                "filename": payload.filename,
                "chunks_indexed": chunks_added,
            }
        except HotelNotFoundError as exc:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Requested hotel was not found.",
            ) from exc
        except ValueError as exc:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Invalid document filename or content.",
            ) from exc

    @app.delete(
        "/api/hotels/{hotel_identifier}/documents/{filename}",
        dependencies=[Depends(require_document_admin)],
    )
    async def delete_hotel_document(
        hotel_identifier: str, filename: str, request: Request
    ) -> dict[str, str | int]:
        registry: HotelRegistry = request.app.state.registry
        kb: HotelKnowledgeBase = request.app.state.knowledge_base
        try:
            hotel = registry.get(hotel_identifier)
            removed = await asyncio.to_thread(kb.delete_document, hotel.id, filename)
            return {
                "hotel_id": hotel.id,
                "filename": filename,
                "chunks_removed": removed,
            }
        except HotelNotFoundError as exc:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Requested hotel was not found.",
            ) from exc
        except ValueError as exc:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Invalid document filename.",
            ) from exc

    @app.post(
        "/api/hotels/{hotel_identifier}/reindex",
        dependencies=[Depends(require_document_admin)],
    )
    async def reindex_hotel_documents(
        hotel_identifier: str, request: Request
    ) -> dict[str, str | int]:
        registry: HotelRegistry = request.app.state.registry
        kb: HotelKnowledgeBase = request.app.state.knowledge_base
        try:
            hotel = registry.get(hotel_identifier)
            chunks_indexed = await asyncio.to_thread(kb.ingest_hotel, hotel.id, True)
            return {"hotel_id": hotel.id, "chunks_indexed": chunks_indexed}
        except HotelNotFoundError as exc:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Requested hotel was not found.",
            ) from exc

    return app
