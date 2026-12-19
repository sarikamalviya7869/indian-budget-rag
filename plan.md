# India Union Budget 2026–2027 RAG Application — Detailed Implementation Plan

> [!IMPORTANT]
> **Human-in-the-Loop (HITL) Workflow:** No packages will be installed and no source code will be written until you review and approve this plan and confirm the open decisions in **Section 1**. Every phase below ends with a verification & sign-off checkpoint.

---

## 1. Open Decisions to Confirm Before Starting

| # | Decision Area | Options / Recommendation | Status |
|---|---|---|---|
| **D1** | **Budget PDFs Dataset** | **Option 1:** Your 4 original URLs (`budget_speech.pdf`, `memo.pdf`, `bag1.pdf`, `frbm1.pdf` — 186 pages)<br>**Option 2 (Recommended):** Replace partial 5-page `bag1.pdf` with full 25-page `budget_at_a_glance.pdf` (206 pages total, adds Ministry & Scheme outlays)<br>**Optional add-on:** `bh1.pdf` (23 pp, *Key Features*) / `Key_to_Budget_Document_2026.pdf` | **Clarify** *(your previous `"Question 1 answer is option b"` may refer to Option 2 here or Option B in D3)* |
| **D2** | **Bilingual & Chart Handling** (`bag1.pdf` / `budget_at_a_glance.pdf`) | **Recommended:** Extract English-side text & tables only + structured Markdown tables for *"Rupee Comes From / Goes To"* charts (prevents Devanagari font/OCR noise from degrading English vector search). | Pending |
| **D3** | **Local HuggingFace Embedding Model** (`langchain-huggingface`) | **Option A:** `BAAI/bge-small-en-v1.5` (~133 MB, 384 dims, fastest CPU)<br>**Option B:** `BAAI/bge-base-en-v1.5` (~438 MB, 768 dims, higher retrieval precision)<br>**Option C:** `sentence-transformers/all-MiniLM-L6-v2` (~90 MB, lightest) | **Confirm Option B?** |
| **D4** | **Groq LLM & Whisper Models** | **LLM Primary:** `openai/gpt-oss-120b` ($0.33/$0.71 per 1M tokens, ~500 tok/s)<br>**LLM Fast (cheaper):** `openai/gpt-oss-20b` ($0.17/$0.36 per 1M tokens, ~1,000 tok/s)<br>**Speech-to-Text (cheaper):** `whisper-large-v3-turbo` ($0.04/hr, ~216x real-time) vs `whisper-large-v3` ($0.111/hr, ~189x real-time, supports translation) | **Approved (`gpt-oss-120b`/`20b` + `whisper-large-v3-turbo`)** |
| **D5** | **Chunking Config** (`RecursiveCharacterTextSplitter`) | **Baseline:** `chunk_size=500`, `chunk_overlap=50`<br>**Data-driven recommendation:** `chunk_size=800, overlap=100` or `1000 / 150` (keeps full tax clauses + effective dates + small tables intact). Configurable in `.env` so we can benchmark both in Phase 3. | Pending choice (`500/50` vs `800/100` vs `1000/150`) |
| **D6** | **Packages to Install in `.venv`** | `pymupdf`, `pymupdf4llm`, `pdfplumber`, `langchain`, `langchain-core`, `langchain-groq`, `langgraph`, `langchain-chroma`, `chromadb`, `langchain-huggingface`, `sentence-transformers`, `langchain-text-splitters`, `python-dotenv`, `pydantic-settings`, `rich` (for clean terminal UI), `pytest` | Pending approval |

---

## 2. Empirical PDF & Data Findings (Already Measured)

Measured on the live `indiabudget.gov.in` Union Budget 2026–2027 PDFs (dated Jan 31 / Feb 1, 2026):

| Document | Pages (Non-Empty) | Chars | Words | Median Chars/Page | Chunks `500/50` | Chunks `800/100` | Chunks `1000/150` | Structural Notes |
|---|---:|---:|---:|---:|---:|---:|---:|---|
| `budget_speech.pdf` | 65 (63) | 111,906 | 15,812 | 1,826 | 311 | 184 | 149 | Clean prose + Part A/B + Indirect tax boxes |
| `memo.pdf` | 100 (97) | 253,064 | 34,931 | 2,633 | 734 | 431 | 346 | Dense tax rules + multi-page tariff/TCS tables |
| `bag1.pdf` *(partial)* | 5 (5) | 15,494 | 1,482 | 2,647 | 44 | 27 | 23 | Bilingual + 2 pie-chart infographics only |
| `budget_at_a_glance.pdf` *(full)* | 25 (23) | 107,366 | 8,065 | 4,875 | 295 | 180 | 149 | Full tables: deficits, financing, schemes, ministries |
| `frbm1.pdf` | 16 (13) | 54,445 | 6,352 | 5,003 | 144 | 94 | 78 | 2-column layout + macro & fiscal target tables |
| `bh1.pdf` *(optional)* | 23 (20) | 40,528 | 3,089 | 1,895 | 114 | 67 | 52 | Visual key highlights summary |

**Why chunking & parsing strategy matters:**
- `frbm1.pdf` uses a **2-column layout** — standard `pypdf` merges columns across lines; `pymupdf` (`sort=True`) / `pymupdf4llm` preserves reading order.
- `memo.pdf` & `budget_at_a_glance.pdf` contain **multi-page numeric tables** — extracting tables as **Markdown** keeps column headers (`Current Rate` vs `Proposed Rate`, `BE 2026-27` vs `RE 2025-26`) aligned.
- In `memo.pdf`, single tax amendments + effective date + `[Clause X]` typically span **600–1,000 characters**; we will test whether `500/50` fragments answers compared to `800/100` or `1000/150`.

---

## 3. Modular Repository Architecture (No Monolith Files)

Each module has a single responsibility (~40–150 lines per file). **Part B** reuses the exact same `src/config`, `src/retrieval`, and `src/graph` modules built in **Part A**.

```text
Genaiproject/
├── .env                         # Local secrets (GROQ_API_KEY - gitignored)
├── .env.example                 # Committed config template (already created)
├── .gitignore                   # Ignores .venv, .env, chroma_db, data/ (already created)
├── pyproject.toml               # Dependencies & project metadata
├── data/
│   ├── raw/                     # Downloaded official PDFs
│   └── processed/               # Cleaned Markdown per PDF for human inspection
├── chroma_db/                   # Local persistent Chroma vector database
├── src/
│   ├── config/
│   │   ├── settings.py          # Pydantic BaseSettings (.env loader & paths)
│   │   └── sources.py           # Registry of PDF URLs, doc_type, fiscal_year
│   ├── ingestion/
│   │   ├── downloader.py        # Download & verify PDFs with checksums/sizes
│   │   ├── pdf_parser.py        # Layout/table-aware PDF -> Markdown per page
│   │   ├── cleaners.py          # Strip blank pages, page numbers, Hindi/OCR noise
│   │   ├── chunker.py           # RecursiveCharacterTextSplitter + rich metadata
│   │   └── indexer.py           # Embed & persist chunks into local ChromaDB
│   ├── retrieval/
│   │   ├── embeddings.py        # Cached local HuggingFaceEmbeddings loader
│   │   ├── vector_store.py      # Chroma client + similarity/MMR + metadata filter
│   │   └── retriever.py         # Retrieval wrapper & formatted citation builder
│   ├── graph/
│   │   ├── state.py             # LangGraph TypedDict state schema
│   │   ├── prompts.py           # System & query-rewrite prompts (strict grounding)
│   │   ├── nodes.py             # rewrite_query, retrieve_docs, generate_answer
│   │   ├── checkpointer.py      # MemorySaver factory (swappable to DB in Part B/5)
│   │   └── workflow.py          # Compile StateGraph -> reusable app object
│   ├── cli/                     # PART A Interface
│   │   ├── commands.py          # Slash commands (/new, /history, /sources, /debug, /quit)
│   │   └── main.py              # Interactive Rich terminal loop
│   └── api/                     # PART B Backend Interface
│       ├── app.py               # FastAPI app, lifespan, CORS middleware
│       ├── schemas.py           # Pydantic request/response & citation schemas
│       └── routes.py            # /health, /sources, /chat, /chat/stream (SSE)
├── frontend/                    # PART B Frontend (React + Vite + Tailwind CSS)
│   └── src/
│       ├── api/client.ts        # Fetch / SSE stream client
│       ├── components/          # ChatWindow, MessageBubble, CitationDrawer, ThreadSidebar
│       └── App.tsx
└── tests/
    ├── test_ingestion.py
    ├── test_retrieval.py
    └── test_graph.py
```

---

## PART A — Terminal-Based Modular RAG Application

Goal: Build, inspect, verify, and tune a complete multi-turn Budget 2026–2027 RAG system running cleanly in the terminal using **LangChain + LangGraph (`MemorySaver`) + ChromaDB + Local HuggingFace Embeddings + Groq**.

### Phase 0: Environment & Configuration Setup
*(Step 1 — `.venv`, `.gitignore`, `.env.example`, `pyproject.toml`, and folder skeleton — is already complete.)*

1. **Install approved packages** into `.venv` via `uv pip install` and lock them in `pyproject.toml`.
2. **Create `src/config/sources.py`** — typed definitions (`BudgetDocument`) mapping each PDF's filename, official `indiabudget.gov.in` URL, `doc_type` (`speech`, `tax_memo`, `budget_glance`, `frbm`), and `fiscal_year`.
3. **Create `src/config/settings.py`** — Pydantic settings loading `.env` (`GROQ_API_KEY`, `GROQ_MODEL`, `GROQ_FAST_MODEL`, `EMBEDDING_MODEL`, `CHUNK_SIZE`, `CHUNK_OVERLAP`, `TOP_K`, Chroma path).
4. **Create a tiny smoke-test script/command** to confirm `.env` + `GROQ_API_KEY` connect to Groq (`openai/gpt-oss-120b` / `openai/gpt-oss-20b`).

> **HITL Checkpoint 0:** You copy `.env.example` → `.env`, add `GROQ_API_KEY`, and confirm the Groq smoke check + installed package versions pass.

---

### Phase 1: PDF Ingestion, Cleaning & Local ChromaDB Indexing

1. **`src/ingestion/downloader.py`**:
   - Downloads selected PDFs into `data/raw/` (skips if already present unless `--force`).
2. **`src/ingestion/pdf_parser.py` & `src/ingestion/cleaners.py`**:
   - Extracts each page with layout & table preservation (`pymupdf4llm` / `pymupdf` + `pdfplumber` fallback for complex tables in `memo.pdf` and `budget_at_a_glance.pdf`).
   - Skips blank separator pages, strips standalone page numbers/headers, handles 2-column reading order in `frbm1.pdf`, and cleans bilingual/chart pages in `bag1.pdf` / `budget_at_a_glance.pdf`.
   - Writes human-readable Markdown files per document into `data/processed/` so **we can inspect the extracted text/tables before indexing**.
3. **`src/ingestion/chunker.py`**:
   - Uses LangChain `RecursiveCharacterTextSplitter` with Markdown-friendly separators (`["\n## ", "\n### ", "\n\n", "\n", ". ", " "]`), configured via `CHUNK_SIZE` and `CHUNK_OVERLAP`.
   - Attaches rich metadata to every `Document` chunk:
     - `source` (e.g., `memo.pdf`)
     - `doc_type` (`speech` | `tax_memo` | `budget_glance` | `frbm`)
     - `page` (1-indexed PDF page number)
     - `section` (nearest Markdown heading when available)
     - `fiscal_year` (`2026-27`)
4. **`src/ingestion/indexer.py` & `src/retrieval/embeddings.py` & `src/retrieval/vector_store.py`**:
   - Loads local HuggingFace embedding model (`BAAI/bge-base-en-v1.5` or approved model) with normalized embeddings.
   - Creates/rebuilds the local persistent `Chroma` collection in `chroma_db/`.
   - Exposes a CLI ingestion entrypoint (`python -m src.ingestion.indexer`) that prints per-PDF page count, chunk count, and timing.

> **HITL Checkpoint 1:** Before running final indexing (or right after inspecting `data/processed/`), you review sample extracted Markdown from `memo.pdf` (tables), `frbm1.pdf` (2-column), and `budget_at_a_glance.pdf` / `bag1.pdf`, then approve the Chroma index build.

---

### Phase 2: LangGraph State Machine & Terminal Chat CLI

1. **`src/graph/state.py`**:
   ```python
   class BudgetRAGState(TypedDict):
       messages: Annotated[list[AnyMessage], add_messages]
       user_query: str
       standalone_query: str
       doc_filter: str | None          # Optional filter: speech | tax_memo | budget_glance | frbm
       retrieved_docs: list[Document]
       citations: list[dict]
       answer: str
   ```
2. **`src/graph/nodes.py` & `src/graph/prompts.py` (Document-Aware Filter & Query Routing):**
   - **`analyze_and_rewrite` node** (uses fast `GROQ_FAST_MODEL` e.g. `openai/gpt-oss-20b`): converts follow-up questions (*"What about for senior citizens?"*) into self-contained search queries and performs **document-aware query routing** to `doc_filter` (`speech`, `tax_memo`, `budget_glance`, `frbm`, or `null` for cross-document queries), while respecting any explicit user filter from the CLI (`/filter`) or React `Sidebar.jsx`.
   - **`retrieve` node**: queries ChromaDB + BM25 RRF (`src/retrieval/retriever.py`) scoped to `effective_doc_filter` with automatic fallback to all documents if filtered hits are sparse (`< 2`).
   - **`generate` node** (uses `GROQ_MODEL` e.g. `openai/gpt-oss-120b`): answers **strictly from retrieved Budget 2026–2027 context**, explicitly states when a figure/topic is not present in the indexed PDFs (zero hallucination), and appends structured `[filename, p. X]` citations.
3. **`src/graph/checkpointer.py` & `src/graph/workflow.py`**:
   - Wires `StateGraph` (`START -> analyze_and_rewrite -> retrieve -> generate -> END`) compiled with `MemorySaver()` for per-`thread_id` conversation history.
4. **`src/cli/main.py` & `src/cli/commands.py`**:
   - Clean terminal REPL powered by `rich`:
     - Multi-turn memory per `thread_id`
     - `/new` (start fresh thread), `/thread <id>` (switch thread), `/debug` (toggle printing retrieved chunks + scores + rewritten query), `/filter <doc_type|all>` (manual doc scope), `/sources` (list indexed PDFs), `/exit`
     - Formatted answer panel + citation table (`Document | Page | Section | Snippet`).

> **HITL Checkpoint 2:** You run the terminal app (`python -m src.cli.main`) and test real Budget 2026–2027 questions interactively with `/debug` mode on to inspect retrieval & citations.

---

### Phase 3: Retrieval Benchmarking & Quality Tuning (Terminal)

1. **Create a curated 12–15 question test set** (`tests/eval_questions.json`) spanning all 4 PDFs:
   - *Speech:* Biopharma SHAKTI outlay, High-Speed Rail corridors, 16th Finance Commission devolution %
   - *Tax Memo:* New Income-tax Act 2025 effective date, Section 202 tax slabs, STT rate hikes, FAST-DS 2026 limits, Data Centre tax holiday till 2047, TCS on overseas tour packages
   - *Budget at a Glance:* Total BE 2026–27 expenditure, Capex vs Effective Capex, Fiscal Deficit % of GDP, Rupee Comes From / Goes To shares
   - *FRBM:* Debt-to-GDP target by 2030–31, BE 2026–27 GDP growth assumption, Major subsidies breakdown
   - *Multi-turn follow-ups:* e.g. *"What is the STT rate change?"* → *"When does it take effect?"*
2. **Benchmark `500/50` vs `800/100` vs `1000/150`** chunk sizes + `top_k` (e.g., `k=5` vs `k=8`) + `similarity` vs `mmr`.
3. **Optional precision upgrade (only if benchmark shows misses):** add lightweight BM25 + vector hybrid retrieval (`EnsembleRetriever` or custom RRF) for exact section/clause numbers (`Section 202`, `FAST-DS`, `HS 2403`).
4. **Add unit tests** (`tests/test_ingestion.py`, `tests/test_retrieval.py`, `tests/test_graph.py`).

> **HITL Checkpoint 3:** Review benchmark results and approve locking Part A before starting Part B (Web App).

---

## PART B — Web Application Conversion (FastAPI + React + Tailwind CSS)

Goal: Expose the validated Part A LangGraph engine over a modern FastAPI backend and a React + Tailwind CSS frontend—**without duplicating any RAG or LangGraph logic**.

### Phase 4A: FastAPI Backend (`src/api/`)

1. **`src/api/schemas.py`**: Pydantic models for `ChatRequest` (`thread_id`, `message`, `doc_filter`), `CitationItem`, `ChatResponse`, `ThreadHistoryResponse`, `SourceDocumentInfo`, `HealthResponse`, and `TranscriptionResponse`.
2. **`src/api/speech.py`**: Server-side Groq Whisper transcription (`whisper-large-v3-turbo`, $0.04/hr — ~2.8x cheaper than `whisper-large-v3` at $0.111/hr) using `python-multipart` and an Indian Union Budget 2026–2027 vocabulary prompt hint.
3. **`src/api/routes.py`**:
   - `GET /api/health` — verifies Chroma collection count & model config.
   - `GET /api/sources` — returns indexed PDFs and processed page counts.
   - `POST /api/chat` — invokes the shared compiled `workflow` with `{"configurable": {"thread_id": req.thread_id}}`.
   - `POST /api/chat/stream` — Server-Sent Events (SSE) endpoint streaming LangGraph node progress (`status`), `citations`, live LLM `token` chunks (`stream_mode=["updates", "messages"]`), and final `done` payload.
   - `POST /api/transcribe` — transcribes browser-recorded audio via Groq Whisper (`whisper-large-v3-turbo`) so the client laptop runs zero heavy local STT models.
   - `GET /api/threads/{thread_id}` — reads conversation history from the LangGraph checkpointer (`graph.get_state(...)`).
4. **`src/api/app.py`**: FastAPI entry point with CORS configured for Vite dev server (`http://localhost:5173`) and startup `lifespan` pre-warming ChromaDB & embeddings once at boot.
5. **Hybrid Retrieval (`src/retrieval/retriever.py`)**: Combines Chroma dense vector search with `rank-bm25` keyword scoring via Reciprocal Rank Fusion (RRF), plus a `min_relevance_score` cutoff (`0.25`) for off-topic queries.

> **HITL Checkpoint 4A:** Test all FastAPI endpoints via Swagger (`/docs`) and `pytest` (`tests/test_api.py`).

---

### Phase 4B: React + Tailwind CSS Frontend (`frontend/`, JavaScript `.jsx`, separate `frontend/.env`)

1. **Prerequisite Check:** Install Node.js LTS (`winget install OpenJS.NodeJS.LTS`), then run `npm install` and `npm run dev` in `frontend/`.
2. **Design System — *Reserve Paper & Ink* (Flat Light Editorial Palette, zero gradients/dark slop):**
   - Page BG `#FAF9F6`, Sidebar/User Bubble `#F3F1EC`, Cards `#FFFFFF`, 1px Hairline `#E4E0D8`, Ink `#171717`, Muted `#5C5A55`, Accent `#14532D` (Reserve Green), Citation Pill `#EDF4EF` / `#C8DEC9`.
   - **Icons Only (No Emojis):** Use `lucide-react` vector icons (`Mic`, `Square`, `ArrowUp`, `FileText`, `BookOpen`, `Menu`, `Plus`, etc.) where needed across buttons, status badges, and drawers; never use emojis in the UI.
3. **Core UI Components:**
   - **Sidebar (`Sidebar.jsx`):** Collapsible on mobile, persists thread list in `localStorage`, switches threads, shows indexed Budget 2026–2027 documents, quick-filter chips (`All`, `Budget Speech`, `Tax Memorandum`, `Budget at a Glance`, `FRBM Policy`), and backend health indicator.
   - **Starter Prompts & Voice Input (`ChatWindow.jsx`):** Pre-built starter chips, lightweight `MediaRecorder` Mic button (60s cap) calling `POST /api/transcribe` and auto-focusing the input box for review before sending, plus live SSE token streaming.
   - **Chat Stream (`MessageBubble.jsx`):** Clean Markdown & `tabular-nums` table rendering (`react-markdown` + `remark-gfm`) with clickable inline citation pills (`[memo.pdf · p. 48]`).
   - **Citation Inspector (`CitationDrawer.jsx`):** Responsive slide-over/side panel showing the exact retrieved PDF excerpt, document title, page number, section, and relevance score.

> **HITL Checkpoint 4B:** Visual UI review & end-to-end browser verification against the live FastAPI backend.

---

### Phase 5: Future Production Upgrades (Post-MVP)

1. **Persistent Database Checkpointer:** Replace `MemorySaver` inside `src/graph/checkpointer.py` with `SqliteSaver` (`langgraph-checkpoint-sqlite`) or `PostgresSaver` (`langgraph-checkpoint-postgres`) so chat threads survive server restarts.
2. **Multi-Year & Extra Budget Documents:** Ingest Union Budget 2024–25 / 2025–26 or Expenditure Profile (`doc/eb/vol1.pdf`) with `fiscal_year` metadata filtering for year-over-year comparisons.
3. **Deployment & Auth (if needed):** Dockerize FastAPI + React build and add rate limiting / API auth.
