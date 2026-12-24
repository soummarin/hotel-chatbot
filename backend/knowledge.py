"""Hotel-isolated vector knowledge management backed by ChromaDB."""

from __future__ import annotations

from dataclasses import dataclass
import json
import logging
from pathlib import Path
import re
from typing import Protocol

import chromadb
from chromadb.api import ClientAPI
from chromadb.api.models.Collection import Collection
from langchain_text_splitters import RecursiveCharacterTextSplitter
from pypdf import PdfReader

from backend.config import Settings
from backend.hotels import HotelRegistry
from backend.models import DocumentInfo, HotelConfig

logger = logging.getLogger(__name__)


class TenantIsolationError(RuntimeError):
    """Raised if a cross-tenant data boundary check fails."""


class EmbeddingSpaceMismatchError(RuntimeError):
    """Raised if a collection's embedding model or dimension mismatches config."""


class EmbeddingProvider(Protocol):
    """Protocol for embedding query and document strings."""

    def embed_documents(self, texts: list[str]) -> list[list[float]]:
        """Embed a list of document chunks."""

    def embed_query(self, text: str) -> list[float]:
        """Embed a single search query."""


@dataclass(frozen=True)
class RetrievedChunk:
    """A single document chunk returned from tenant-scoped retrieval."""

    id: str
    text: str
    source: str
    page: int | None
    score: float
    hotel_id: str


def collection_name_for(hotel_id: str) -> str:
    """Return a deterministic Chroma-safe collection name for one hotel."""
    sanitized = re.sub(r"[^a-zA-Z0-9._-]", "_", hotel_id.strip().lower())
    name = f"hotel_{sanitized}"[:63]
    if not name[-1].isalnum():
        name = f"{name[:-1]}0"
    return name


class HotelKnowledgeBase:
    """Manages isolated per-hotel Chroma collections, ingestion, and retrieval."""

    def __init__(
        self,
        registry: HotelRegistry,
        settings: Settings,
        embedding_provider: EmbeddingProvider,
        embedding_model_name: str | None = None,
    ) -> None:
        self.registry = registry
        self.settings = settings
        self.embedding_provider = embedding_provider
        self.embedding_model_name = embedding_model_name or settings.embedding_model
        self.settings.vector_db_dir.mkdir(parents=True, exist_ok=True)
        self.client: ClientAPI = chromadb.PersistentClient(
            path=str(self.settings.vector_db_dir)
        )
        self._embedding_dim: int | None = None
        self._splitter = RecursiveCharacterTextSplitter(
            chunk_size=self.settings.chunk_size,
            chunk_overlap=self.settings.chunk_overlap,
            length_function=len,
            separators=["\n## ", "\n### ", "\n\n", "\n", ". ", " ", ""],
            is_separator_regex=False,
        )

    @property
    def embedding_dim(self) -> int:
        """Lazily determine and cache the active embedding vector dimension."""
        if self._embedding_dim is None:
            probe = self.embedding_provider.embed_query("dimension probe")
            self._embedding_dim = len(probe)
        return self._embedding_dim

    def _get_or_create_collection(
        self, hotel: HotelConfig, reset_on_mismatch: bool = False
    ) -> Collection:
        """Open the dedicated Chroma collection for a hotel and verify space metadata."""
        col_name = collection_name_for(hotel.id)
        existing_names = {c.name for c in self.client.list_collections()}

        if col_name in existing_names:
            collection = self.client.get_collection(name=col_name)
            meta = collection.metadata or {}
            stored_model = meta.get("embedding_model")
            stored_dim = meta.get("embedding_dim")
            stored_hotel = meta.get("hotel_id")
            if (
                stored_hotel != hotel.id
                or stored_model != self.embedding_model_name
                or stored_dim != self.embedding_dim
            ):
                if reset_on_mismatch:
                    logger.warning(
                        "Rebuilding collection %s due to metadata/embedding change (%s/%s -> %s/%s)",
                        col_name,
                        stored_model,
                        stored_dim,
                        self.embedding_model_name,
                        self.embedding_dim,
                    )
                    self.client.delete_collection(name=col_name)
                else:
                    raise EmbeddingSpaceMismatchError(
                        f"Collection {col_name} mismatch: expected "
                        f"({hotel.id}, {self.embedding_model_name}, {self.embedding_dim}), "
                        f"found ({stored_hotel}, {stored_model}, {stored_dim}). Re-index required."
                    )
            else:
                return collection

        return self.client.get_or_create_collection(
            name=col_name,
            metadata={
                "hnsw:space": "cosine",
                "hotel_id": hotel.id,
                "embedding_model": self.embedding_model_name,
                "embedding_dim": self.embedding_dim,
            },
        )

    def _load_file_sections(self, doc_path: Path) -> list[tuple[int, str]]:
        """Extract (page_number, text) tuples from PDF, Markdown, or plain text files."""
        suffix = doc_path.suffix.lower()
        if suffix == ".pdf":
            reader = PdfReader(str(doc_path))
            sections: list[tuple[int, str]] = []
            for idx, page in enumerate(reader.pages):
                text = (page.extract_text() or "").strip()
                if text:
                    sections.append((idx, text))
            return sections

        if suffix in {".md", ".txt"}:
            text = doc_path.read_text(encoding="utf-8").strip()
            return [(0, text)] if text else []

        logger.warning("Unsupported document format ignored: %s", doc_path)
        return []

    def _chunk_document(
        self, hotel: HotelConfig, doc_path: Path
    ) -> tuple[list[str], list[str], list[dict[str, str | int]]]:
        """Split one hotel document into deterministic IDs, texts, and tenant metadata."""
        ids: list[str] = []
        texts: list[str] = []
        metadatas: list[dict[str, str | int]] = []
        is_markdown = doc_path.suffix.lower() == ".md"

        for page_num, raw_text in self._load_file_sections(doc_path):
            if is_markdown:
                sections = [
                    part.strip()
                    for part in re.split(r"(?=^##\s+)", raw_text, flags=re.MULTILINE)
                    if part.strip()
                ]
                chunks: list[str] = []
                for sec in sections:
                    if len(sec) <= self.settings.chunk_size:
                        chunks.append(sec)
                    else:
                        chunks.extend(self._splitter.split_text(sec))
            else:
                chunks = self._splitter.split_text(raw_text)

            for chunk_idx, chunk_text in enumerate(chunks):
                cleaned = chunk_text.strip()
                if not cleaned:
                    continue
                chunk_id = f"{hotel.id}:{doc_path.name}:{page_num}:{chunk_idx}"
                ids.append(chunk_id)
                texts.append(cleaned)
                metadatas.append(
                    {
                        "id": chunk_id,
                        "hotel_id": hotel.id,
                        "source": doc_path.name,
                        "page": int(page_num),
                    }
                )
        return ids, texts, metadatas

    def ingest_hotel(self, hotel_id: str, reset: bool = False) -> int:
        """Index or synchronize all knowledge documents for a single hotel."""
        hotel = self.registry.get(hotel_id)
        col_name = collection_name_for(hotel.id)

        if reset and col_name in {c.name for c in self.client.list_collections()}:
            self.client.delete_collection(name=col_name)

        collection = self._get_or_create_collection(hotel, reset_on_mismatch=True)
        doc_paths = self.registry.get_document_paths(hotel.id)
        active_sources = {p.name for p in doc_paths}

        # Prune chunks from removed documents inside this hotel's collection only.
        existing = collection.get(include=["metadatas"])
        stale_ids = [
            item_id
            for item_id, meta in zip(existing.get("ids", []), existing.get("metadatas", []))
            if meta and meta.get("source") not in active_sources
        ]
        if stale_ids:
            collection.delete(ids=stale_ids)

        all_ids: list[str] = []
        all_texts: list[str] = []
        all_metas: list[dict[str, str | int]] = []
        for doc_path in doc_paths:
            ids, texts, metas = self._chunk_document(hotel, doc_path)
            all_ids.extend(ids)
            all_texts.extend(texts)
            all_metas.extend(metas)

        # Remove orphaned chunk IDs for modified files whose chunk count shrank.
        expected_ids = set(all_ids)
        obsolete_ids = [
            item_id for item_id in existing.get("ids", []) if item_id not in expected_ids
        ]
        if obsolete_ids:
            collection.delete(ids=obsolete_ids)

        if not all_ids:
            return 0

        embeddings = self.embedding_provider.embed_documents(all_texts)
        collection.upsert(
            ids=all_ids,
            documents=all_texts,
            embeddings=embeddings,
            metadatas=all_metas,
        )
        logger.info(
            "Indexed %d chunks from %d documents for hotel %s",
            len(all_ids),
            len(doc_paths),
            hotel.id,
        )
        return len(all_ids)

    def ensure_all_indexed(self) -> dict[str, int]:
        """Ensure every registered hotel has a valid, compatible index."""
        summary: dict[str, int] = {}
        for hotel in self.registry.list_hotels():
            col_name = collection_name_for(hotel.id)
            existing_names = {c.name for c in self.client.list_collections()}
            needs_index = col_name not in existing_names
            if not needs_index:
                try:
                    col = self._get_or_create_collection(hotel, reset_on_mismatch=False)
                    needs_index = col.count() == 0 and bool(
                        self.registry.get_document_paths(hotel.id)
                    )
                except EmbeddingSpaceMismatchError:
                    needs_index = True
            if needs_index:
                summary[hotel.id] = self.ingest_hotel(hotel.id, reset=True)
            else:
                col = self._get_or_create_collection(hotel, reset_on_mismatch=False)
                summary[hotel.id] = col.count()
        return summary

    def upsert_document(self, hotel_id: str, filename: str, content: str) -> int:
        """Create or update a Markdown/text document for one hotel and re-index it."""
        hotel = self.registry.get(hotel_id)
        if "/" in filename or "\\" in filename or ".." in filename:
            raise ValueError("Invalid document filename")
        docs_dir = self.registry.get_docs_dir(hotel.id)
        target = (docs_dir / filename).resolve()
        if not target.is_relative_to(docs_dir):
            raise ValueError("Document path escapes hotel directory")

        target.write_text(content, encoding="utf-8")

        # Keep hotel.json document manifest synchronized if explicit list is used.
        config_path = docs_dir.parent / "hotel.json"
        if config_path.exists():
            raw = json.loads(config_path.read_text(encoding="utf-8"))
            docs_list = raw.get("documents", [])
            if docs_list and filename not in docs_list:
                docs_list.append(filename)
                raw["documents"] = docs_list
                config_path.write_text(
                    json.dumps(raw, indent=2, ensure_ascii=False) + "\n",
                    encoding="utf-8",
                )
                self.registry.reload()

        collection = self._get_or_create_collection(hotel, reset_on_mismatch=True)
        collection.delete(
            where={
                "$and": [
                    {"hotel_id": {"$eq": hotel.id}},
                    {"source": {"$eq": filename}},
                ]
            }
        )

        ids, texts, metas = self._chunk_document(hotel, target)
        if not ids:
            return 0

        embeddings = self.embedding_provider.embed_documents(texts)
        collection.upsert(
            ids=ids,
            documents=texts,
            embeddings=embeddings,
            metadatas=metas,
        )
        return len(ids)

    def delete_document(self, hotel_id: str, filename: str) -> int:
        """Delete one document and its vectors strictly for the specified hotel."""
        hotel = self.registry.get(hotel_id)
        if "/" in filename or "\\" in filename or ".." in filename:
            raise ValueError("Invalid document filename")

        collection = self._get_or_create_collection(hotel, reset_on_mismatch=False)
        existing = collection.get(
            where={
                "$and": [
                    {"hotel_id": {"$eq": hotel.id}},
                    {"source": {"$eq": filename}},
                ]
            },
            include=[],
        )
        deleted_ids = existing.get("ids", [])
        if deleted_ids:
            collection.delete(ids=deleted_ids)

        docs_dir = self.registry.get_docs_dir(hotel.id)
        target = (docs_dir / filename).resolve()
        if target.is_relative_to(docs_dir) and target.exists():
            target.unlink()

        config_path = docs_dir.parent / "hotel.json"
        if config_path.exists():
            raw = json.loads(config_path.read_text(encoding="utf-8"))
            docs_list = raw.get("documents", [])
            if filename in docs_list:
                raw["documents"] = [d for d in docs_list if d != filename]
                config_path.write_text(
                    json.dumps(raw, indent=2, ensure_ascii=False) + "\n",
                    encoding="utf-8",
                )
                self.registry.reload()

        return len(deleted_ids)

    def list_documents(self, hotel_id: str) -> list[DocumentInfo]:
        """List indexed sources and chunk counts for one hotel."""
        hotel = self.registry.get(hotel_id)
        col_name = collection_name_for(hotel.id)
        if col_name not in {c.name for c in self.client.list_collections()}:
            return []
        collection = self._get_or_create_collection(hotel, reset_on_mismatch=False)
        items = collection.get(
            where={"hotel_id": {"$eq": hotel.id}},
            include=["metadatas"],
        )
        counts: dict[str, int] = {}
        for meta in items.get("metadatas", []):
            if not meta:
                continue
            if meta.get("hotel_id") != hotel.id:
                raise TenantIsolationError("Cross-tenant metadata detected in collection")
            src = str(meta.get("source", "unknown"))
            counts[src] = counts.get(src, 0) + 1
        return [
            DocumentInfo(source=src, chunk_count=cnt)
            for src, cnt in sorted(counts.items())
        ]

    def retrieve(
        self,
        hotel_id: str,
        query: str,
        k: int | None = None,
        score_threshold: float | None = None,
    ) -> list[RetrievedChunk]:
        """Retrieve relevant document chunks strictly scoped to one hotel."""
        hotel = self.registry.get(hotel_id)
        top_k = k if k is not None else self.settings.rag_top_k
        threshold = (
            score_threshold
            if score_threshold is not None
            else self.settings.rag_relevance_threshold
        )

        col_name = collection_name_for(hotel.id)
        if col_name not in {c.name for c in self.client.list_collections()}:
            return []

        collection = self._get_or_create_collection(hotel, reset_on_mismatch=False)
        total = collection.count()
        if total == 0:
            return []

        query_vec = self.embedding_provider.embed_query(query)
        result = collection.query(
            query_embeddings=[query_vec],
            n_results=min(top_k, total),
            where={"hotel_id": {"$eq": hotel.id}},
            include=["documents", "metadatas", "distances"],
        )

        ids = (result.get("ids") or [[]])[0]
        docs = (result.get("documents") or [[]])[0]
        metas = (result.get("metadatas") or [[]])[0]
        dists = (result.get("distances") or [[]])[0]

        chunks: list[RetrievedChunk] = []
        for chunk_id, text, meta, dist in zip(ids, docs, metas, dists):
            if not meta or meta.get("hotel_id") != hotel.id:
                raise TenantIsolationError(
                    f"Cross-tenant retrieval violation detected for hotel {hotel.id}: {meta}"
                )
            similarity = 1.0 - float(dist)
            if similarity < threshold:
                continue
            chunks.append(
                RetrievedChunk(
                    id=str(meta.get("id", chunk_id)),
                    text=str(text),
                    source=str(meta.get("source", "unknown")),
                    page=int(meta["page"]) if meta.get("page") is not None else None,
                    score=round(similarity, 4),
                    hotel_id=hotel.id,
                )
            )

        chunks.sort(key=lambda c: c.score, reverse=True)
        return chunks
