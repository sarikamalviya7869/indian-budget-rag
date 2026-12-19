# Deployment Guide — India Union Budget 2026–2027 RAG

## Why Serverless Functions Won't Fit the Backend
The FastAPI backend loads **PyTorch + `sentence-transformers` (`BAAI/bge-base-en-v1.5`, ~438 MB) + local `chroma_db/` + `MemorySaver`** in memory. It needs a persistent container or VM with **at least 2 GB RAM** (4 GB recommended).

---

## Recommended Production Architecture (Split Hosting)

### 1. Deploy Backend (FastAPI + ChromaDB + Groq)
Use **Render**, **Railway**, **Fly.io**, or any **Ubuntu VPS** with the included `Dockerfile`:

1. Build & run the container (or connect your GitHub repo to Render/Railway using Docker):
   ```bash
   docker build -t budget-rag-api .
   docker run -p 8000:8000 \
     -e GROQ_API_KEY=your_key \
     -e CORS_ORIGINS=https://your-frontend-domain.vercel.app \
     budget-rag-api
   ```
2. Set these **Environment Variables** on your backend host:
   - `GROQ_API_KEY` — your Groq API key
   - `GROQ_MODEL=openai/gpt-oss-120b`
   - `GROQ_FAST_MODEL=openai/gpt-oss-20b`
   - `GROQ_WHISPER_MODEL=whisper-large-v3-turbo`
   - `CORS_ORIGINS=https://your-frontend-domain.vercel.app`
3. Verify `/api/health` returns `{"status": "ok", "chroma_chunks": 753, "groq_configured": true}`.

*(Note: If you re-deploy without baking `chroma_db/` into the image, mount a persistent volume at `/app/chroma_db` and run `python -m src.ingestion.indexer` once.)*

---

### 2. Deploy Frontend (React + Vite + Tailwind)
Deploy `frontend/` as a static site on **Vercel**, **Cloudflare Pages**, or **Netlify**:

1. **Root Directory:** `frontend`
2. **Build Command:** `npm run build`
3. **Output Directory:** `dist`
4. **Environment Variable:**
   - `VITE_API_BASE_URL=https://your-backend-domain.onrender.com` *(must use `https://` in production so browser `MediaRecorder` mic permissions work — browsers block mic access on non-localhost `http://` origins)*

---

## Production Checklist
- Use **HTTPS** on both frontend and backend (required for `navigator.mediaDevices.getUserMedia` voice recording).
- When scaling to multiple backend workers or restarts, swap `MemorySaver` in `src/graph/checkpointer.py` for `SqliteSaver` (with a persistent volume) or `PostgresSaver`.
