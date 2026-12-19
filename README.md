# India Union Budget 2026–2027 RAG Application

Modular RAG assistant for India's **Union Budget 2026–2027** built with **LangChain**, **LangGraph** (`MemorySaver`), **ChromaDB**, local **HuggingFace** embeddings (`BAAI/bge-base-en-v1.5`), **Groq** LLMs + **Groq Whisper** speech-to-text, **FastAPI**, and **React + Tailwind CSS**.

## Sources Indexed
- `budget_speech.pdf` — Budget Speech 2026–2027
- `memo.pdf` — Memorandum Explaining the Provisions in the Finance Bill, 2026
- `budget_at_a_glance.pdf` — Budget at a Glance 2026–2027
- `frbm1.pdf` — Statements of Fiscal Policy under the FRBM Act, 2003

## Setup
1. Copy `.env.example` to `.env` in the project root and set `GROQ_API_KEY`:
   ```powershell
   Copy-Item .env.example .env
   ```
2. *(Already indexed in `chroma_db/` — 753 chunks.)* To re-ingest from scratch:
   ```powershell
   .venv\Scripts\python.exe -m src.ingestion.indexer
   ```

## Part A: Terminal CLI
```powershell
.venv\Scripts\python.exe -m src.cli.main
```
Supports `/new`, `/thread <id>`, `/filter <speech|tax_memo|budget_glance|frbm|all>`, `/sources`, `/history`, `/debug`, `/exit`.

## Part B: FastAPI Backend + React Frontend
1. **Terminal 1 — FastAPI Backend** (`http://127.0.0.1:8000`, docs at `/docs`):
   ```powershell
   .venv\Scripts\python.exe -m src.api.app
   ```
2. **Terminal 2 — React + Tailwind Frontend** (`http://localhost:5173`, requires Node.js LTS):
   ```powershell
   cd frontend
   npm install
   npm run dev
   ```

## Tests
```powershell
.venv\Scripts\python.exe -m pytest -v
```
