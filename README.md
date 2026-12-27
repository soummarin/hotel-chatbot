# Hotel Chatbot: Multilingual RAG Concierge for Several Hotels

**Hotel Chatbot** is a reusable, tenant-isolated **Multi-Hotel AI Concierge** platform built with **React**, **TypeScript**, **FastAPI**, **LangChain**, **ChromaDB**, **HuggingFace Multilingual Embeddings**, and **Ollama**.

Each registered hotel operates with its own independent JSON configuration, custom theme and visual branding, verified structured facts, dedicated ChromaDB vector collection, and SQLite-persisted conversational sessions.

---

## Demo

![Hotel Chatbot answering two questions with its sources, then switching to Arabic](docs/demo/demo.gif)

Recorded locally with `gemma3:1b` on Ollama and the fictional hotel Azure Bay. The answers come from its sample document. Waiting time is cut.

## Architecture

```text
React + TypeScript + Vite (frontend/)
  │  Dynamic hotel theme CSS variables, FR / EN / AR (RTL), Markdown rendering,
  │  hotel switcher (?hotel=<slug>), mobile-safe drawer, localStorage session IDs
  ▼  HTTP / JSON (CORS restricted via config)
FastAPI Backend (api.py -> backend/app.py)
  ├─ HotelRegistry (backend/hotels.py)
  │    └─ Loads & validates hotels/<slug>/hotel.json (ID/slug lookup, branding, facts)
  ├─ HotelKnowledgeBase (backend/knowledge.py)
  │    └─ Dedicated ChromaDB collection per hotel (`hotel_<id>`) + `hotel_id` metadata filter
  ├─ SessionStore (backend/memory.py)
  │    └─ SQLite persistent sessions (`data/sessions.db`) with strict cross-hotel ownership checks
  ├─ Security (backend/security.py)
  │    └─ Opt-in admin token guard on document routes + per-client chat rate limiting
  ├─ ConciergeService (backend/rag.py)
  │    └─ Multilingual detection (FR/EN/AR), follow-up query contextualization,
  │       cosine relevance thresholding, prompt-injection guard, localized fallback
  └─ LLMProvider (backend/llm.py)
       └─ Configurable Ollama (`gemma3:1b` default) or `mock` provider for tests
```

---

## Core Capabilities

### Multi-Hotel Isolation
- **Isolated Knowledge Collections**: Every hotel has its own ChromaDB collection (`hotel_<id>`), its own `hotel_id` metadata tag on every chunk, mandatory `where={"hotel_id": {"$eq": hotel.id}}` server-side filtering, and a post-retrieval tenant assertion (`TenantIsolationError`).
- **Validated Registry**: [HotelRegistry](backend/hotels.py) validates every `hotels/<slug>/hotel.json` against [HotelConfig](backend/models.py) and resolves hotels strictly by ID or slug (`404` for unknown identifiers).
- **Dynamic Branding**: Switching hotels dynamically updates logo, backdrop, welcome copy, suggested prompts, and CSS color tokens via `src/utils/theme.ts` without modifying React code.

### RAG Pipeline
1. **Document Ingestion & Chunking**: [HotelKnowledgeBase](backend/knowledge.py) extracts PDFs page-by-page (`pypdf`) and splits Markdown/text documents on section boundaries (`CHUNK_SIZE=600`, `CHUNK_OVERLAP=100`).
2. **Multilingual Vector Indexing**: Uses normalized `sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2` embeddings (384 dimensions) in ChromaDB cosine space (`hnsw:space: cosine`). Each collection records `embedding_model` and `embedding_dim` metadata so incompatible embedding spaces are never mixed.
3. **Thresholded Retrieval & Grounding**: Chunks below `RAG_RELEVANCE_THRESHOLD` (`0.24`) are discarded. Verified structured facts from `hotel.json` and retrieved chunks are injected into a strict concierge prompt ([backend/prompts.py](backend/prompts.py)).
4. **Safety Guards & Fallback**: Explicit prompt-injection attempts, live booking/availability confirmation requests, and out-of-scope queries with no grounded retrieval trigger deterministic localized fallback messages instead of letting the LLM speculate.

### Conversational Memory
- [SessionStore](backend/memory.py) persists sessions and message history in SQLite (`data/sessions.db`).
- Every `session_id` is bound to a single `hotel_id`; attempting to reuse Hotel A's `session_id` on Hotel B returns HTTP `403 Forbidden`.
- Recent history (`MAX_HISTORY_MESSAGES=8`) is passed to the prompt and used by `build_retrieval_queries()` to contextualize short follow-up questions (for example, *"Et les horaires ?"* after asking about the Spa).
- The React client remembers per-hotel session IDs in `localStorage` (`hotel_chatbot_session_<hotel_id>`) and allows resetting via **New conversation**.

### Multilingual Support (FR / EN / AR + RTL)
- Supports **French (`fr`)**, **English (`en`)**, and **Arabic (`ar`)** across UI chrome (`frontend/src/i18n/`), hotel configuration copy, cross-lingual retrieval, and LLM responses.
- When `language` is `"auto"`, [detect_message_language()](backend/language.py) detects Arabic script or FR/EN wording; explicit UI language selections (`FR` / `EN` / `AR`) are respected directly.
- Selecting Arabic switches `<html lang="ar" dir="rtl">`, applies logical Tailwind/CSS spacing (`ms-*`, `pe-*`, `border-s-*`), and loads `Noto Sans Arabic`.

---

## Technology Stack

| Layer | Technology |
|---|---|
| Frontend | React 19, TypeScript, Vite 8, Tailwind CSS 3, Framer Motion, Lucide Icons, Axios |
| Backend API | FastAPI, Uvicorn, Pydantic v2, Pydantic Settings |
| Vector Store | ChromaDB (`PersistentClient`, per-hotel cosine collections) |
| Embeddings | HuggingFace `sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2` (384-dim, FR/EN/AR) |
| RAG & Splitting | LangChain (`langchain-core`, `langchain-huggingface`, `langchain-ollama`, `langchain-text-splitters`), `pypdf` |
| LLM Runtime | Ollama (`gemma3:1b` default, configurable URL & model) |
| Session Memory | SQLite (`sqlite3`, persistent hotel-scoped sessions) |
| Testing | Pytest (backend + API isolation), Vitest + React Testing Library (frontend) |

---

## Repository Layout

```text
├── api.py                        # FastAPI ASGI entrypoint (`uvicorn api:app`)
├── build_index.py                # CLI indexer (`--hotel <slug|all> --reset`)
├── embeddings_config.py          # Cached multilingual embedding factory
├── generate_pdf.py               # Legacy brochure PDF generator (retained for reference only)
├── rag_engine.py                 # CLI / Python RAG helper (`query_rag`)
├── run_tests.py                  # Optional live-Ollama evaluation tests
├── requirements.txt              # Python backend dependencies
├── pyproject.toml                # Pytest configuration
├── .env.example                  # Sample backend environment configuration
├── backend/
│   ├── app.py                    # FastAPI app factory, lifespan init, routes, CORS
│   ├── config.py                 # Settings derived from project root (`BASE_DIR`)
│   ├── hotels.py                 # Hotel registry and config validation
│   ├── knowledge.py              # Per-hotel ChromaDB indexing, CRUD, isolated retrieval
│   ├── language.py               # FR/EN/AR language detection and localized fallbacks
│   ├── llm.py                    # Ollama & Mock LLM provider implementations
│   ├── memory.py                 # Persistent SQLite session memory
│   ├── models.py                 # Pydantic schemas
│   ├── prompts.py                # Dynamic multi-hotel prompts & follow-up contextualizer
│   ├── rag.py                    # ConciergeService orchestration
│   └── security.py               # Admin token dependency & sliding-window rate limiter
├── docs/
│   └── HOTEL_DATA_AUDIT.md       # Phase Zero audit & embedding evaluation
├── hotels/
│   ├── renaissance-tlemcen/      # Hotel A (verified facts from brochure + recovered FAQ)
│   └── azure-bay-demo/           # Hotel B (clearly fictional demonstration hotel)
├── tests/                        # Deterministic backend unit, config, isolation & API tests
└── frontend/                     # React + TypeScript + Vite SPA (see frontend/README.md)
```

---

## Installation

### 1. Backend Environment (Python 3.11+)

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

### 2. Frontend Dependencies (Node.js 20+)

```bash
cd frontend
npm install
```

---

## Configuration

Copy `.env.example` to `.env` at the repository root and adjust as needed:

```bash
cp .env.example .env
```

Backend environment variables ([backend/config.py](backend/config.py)):
- `LLM_PROVIDER`: `ollama` (default) or `mock`
- `OLLAMA_BASE_URL`: Ollama server URL (default `http://localhost:11434`)
- `OLLAMA_MODEL`: Ollama model tag (default `gemma3:1b`)
- `LLM_TEMPERATURE`: Generation temperature in `[0.0, 1.0]` (default `0.1`)
- `OLLAMA_TIMEOUT_SECONDS`: Ollama request timeout in seconds (default `45.0`)
- `EMBEDDING_MODEL`: HuggingFace embedding model (default `sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2`)
- `EMBEDDING_DEVICE`: PyTorch device for embeddings (`cpu` default for cross-OS stability, or `mps`/`cuda`/`auto`)
- `EMBEDDING_LOCAL_FILES_ONLY`: Set `true` to load from local HuggingFace cache without network checks (default `false`)
- `RAG_TOP_K`: Maximum retrieved chunks per query (default `5`)
- `RAG_RELEVANCE_THRESHOLD`: Minimum cosine similarity in `[0, 1]` to accept a retrieved chunk (default `0.24`)
- `CHUNK_SIZE` / `CHUNK_OVERLAP`: Document splitter character window and overlap (defaults `600` / `100`)
- `MAX_HISTORY_MESSAGES`: Recent turns injected into conversation context (default `8`)
- `MAX_MESSAGE_LENGTH`: Maximum allowed guest message characters (default `2000`)
- `CORS_ORIGINS`: Comma-separated allowed frontend origins (default `http://localhost:5173,http://127.0.0.1:5173,http://localhost:4173,http://127.0.0.1:4173`)
- `AUTO_INDEX_ON_STARTUP`: Automatically indexes unindexed hotel collections on API startup (default `true`)
- `ENABLE_DOCUMENT_MANAGEMENT`: Disabled (`false`) by default; must be `true` with `ADMIN_API_TOKEN` set to enable document CRUD/reindex routes
- `ADMIN_API_TOKEN`: Secret bearer / `X-Admin-Token` value required by document management endpoints when enabled
- `CHAT_RATE_LIMIT_REQUESTS` / `CHAT_RATE_LIMIT_WINDOW_SECONDS`: Sliding-window chat limit per client IP (default `30` requests per `60` seconds; `0` disables)

Frontend environment variables ([frontend/.env.example](frontend/.env.example)):
- `VITE_API_BASE_URL`: Backend API base URL (default `http://localhost:8000`)

---

## Ollama & Embedding Model Setup

### Ollama Setup

```bash
brew install ollama         # macOS (or install from https://ollama.com)
ollama serve                # start local Ollama daemon
ollama pull gemma3:1b       # pull the default lightweight multilingual model
```

If Ollama is offline or unavailable, the API remains reachable (`status: "degraded"` on `/api/health`) and degrades gracefully by returning verified retrieved snippets or localized reception guidance instead of failing with HTTP 500.

### Embedding Model Setup

Hotel Chatbot defaults to `sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2` (384 dimensions, ~470 MB), which supports **French, English, and Arabic** cross-lingual retrieval while fitting comfortably alongside `gemma3:1b` on 8 GB RAM machines.

Alternative multilingual models can be configured via `EMBEDDING_MODEL` (for example `sentence-transformers/paraphrase-multilingual-mpnet-base-v2` at 768 dims or `BAAI/bge-m3` at 1024 dims). Whenever changing `EMBEDDING_MODEL`, rebuild indexes cleanly:

```bash
python build_index.py --hotel all --reset
```

---

## Adding a New Hotel & Managing Documents

1. Create a directory under `hotels/<your-hotel-slug>/` with a `docs/` subdirectory:
   ```text
   hotels/<your-hotel-slug>/
   ├── hotel.json
   └── docs/
       └── hotel_guide.md
   ```
2. Add custom logo/backdrop assets under `frontend/public/hotels/<your-hotel-slug>/` and reference them in `branding.logo_url` and `branding.background_url`.
3. Define `hotel.json` following the `HotelConfig` schema in [backend/models.py](backend/models.py).
4. Index the new hotel:
   ```bash
   python build_index.py --hotel <your-hotel-slug> --reset
   ```
5. Open `http://localhost:5173/?hotel=<your-hotel-slug>` or switch properties from the sidebar.

To manage `.md` / `.txt` documents via API, set `ENABLE_DOCUMENT_MANAGEMENT=true` and `ADMIN_API_TOKEN=<strong-secret>`, then pass `X-Admin-Token: <strong-secret>` (or `Authorization: Bearer <strong-secret>`):
- `GET /api/hotels/{hotel_id}/documents` — List indexed documents and chunk counts
- `POST /api/hotels/{hotel_id}/documents` — Create or update a document and refresh its vectors
- `DELETE /api/hotels/{hotel_id}/documents/{filename}` — Delete a document and its vectors for that hotel only
- `POST /api/hotels/{hotel_id}/reindex` — Rebuild that hotel's collection

---

## Running Locally

### 1. Start Ollama

```bash
ollama serve
```

### 2. Start the FastAPI Backend

```bash
source .venv/bin/activate
python build_index.py --hotel all --reset   # initial indexing (or on doc updates)
uvicorn api:app --host 0.0.0.0 --port 8000 --reload
```

*(Tip: Once the embedding model is cached locally, set `EMBEDDING_LOCAL_FILES_ONLY=true` in `.env` for faster offline startup.)*

Health check: `GET http://localhost:8000/api/health`

### 3. Start the React Frontend

```bash
cd frontend
npm run dev
```

Open `http://localhost:5173` (or `http://localhost:5173/?hotel=azure-bay-demo` to preview the fictional demo hotel).

---

## Testing

### Backend Automated Tests (Deterministic, No Ollama Required)

```bash
pytest tests/ -v
```

### Optional Live-Ollama Evaluation Tests

With Ollama running locally (`ollama serve`):

```bash
pytest run_tests.py -v
```

### Frontend Checks & Tests

```bash
cd frontend
npm run build   # TypeScript check + Vite production bundle
npm run lint    # ESLint verification
npm test        # Vitest + React Testing Library suite
```

---

## Known Limitations

- **1B LLM Multilingual Nuance**: `gemma3:1b` runs comfortably on 8 GB RAM consumer hardware, but a 1B parameter model can occasionally give less precise phrasing on nuanced Arabic or multi-constraint prompts than larger models (`OLLAMA_MODEL` can be changed to a larger model such as `gemma3:4b` on stronger hardware).
- **Non-Streaming Chat Responses**: `POST /api/chat` returns complete responses once generation finishes rather than token-by-token SSE streaming.
- **Dense-Only Retrieval**: Retrieval uses multilingual semantic embeddings (`paraphrase-multilingual-MiniLM-L12-v2`) without hybrid BM25 lexical matching.
- **Unpublished Source Data**: For Renaissance Tlemcen, unpublished details (direct phone, email, room pricing, and certain outlet schedules) are intentionally absent and trigger the hotel's front-desk fallback guidance.
- **Portfolio / Single-Node Scope**: Embedded ChromaDB (`PersistentClient`), SQLite session storage, and the in-memory `SlidingWindowRateLimiter` assume a single backend worker process (`uvicorn` without multi-worker scaling); session read/delete endpoints rely on unguessable `session_id` UUIDs without guest login accounts.
