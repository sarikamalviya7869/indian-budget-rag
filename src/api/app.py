"""FastAPI application entrypoint for the Union Budget 2026-2027 RAG web backend."""

from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
import uvicorn

from src.api.routes import router
from src.config.settings import Settings, get_settings
from src.graph.workflow import compile_rag_graph
from src.retrieval.vector_store import get_vector_store


def create_app(
    *,
    settings: Settings | None = None,
    custom_graph=None,
    skip_warmup: bool = False,
) -> FastAPI:
    """Create and configure the FastAPI application."""
    cfg = settings or get_settings()

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        app.state.settings = cfg
        app.state.rag_graph = custom_graph
        app.state.chroma_chunks = 0

        if not skip_warmup:
            print("Warming up ChromaDB & local embedding model...")
            if cfg.chroma_dir.exists():
                store = get_vector_store(cfg)
                app.state.chroma_chunks = store._collection.count()  # noqa: SLF001
            if custom_graph is None and cfg.groq_api_key and cfg.groq_api_key != "your_groq_api_key_here":
                app.state.rag_graph = compile_rag_graph(settings=cfg)
            print(f"Backend ready ({app.state.chroma_chunks} chunks indexed).")
        yield

    app = FastAPI(
        title="India Union Budget 2026-2027 RAG API",
        version="0.1.0",
        lifespan=lifespan,
    )
    app.add_middleware(
        CORSMiddleware,
        allow_origins=cfg.cors_origin_list,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )
    app.include_router(router)
    return app


app = create_app()


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(description="Run Budget 2026-27 FastAPI server.")
    parser.add_argument("--reload", action="store_true", help="Enable auto-reload watching src/ only.")
    args = parser.parse_args()

    cfg = get_settings()
    uvicorn.run(
        "src.api.app:app",
        host=cfg.api_host,
        port=cfg.api_port,
        reload=args.reload,
        reload_dirs=["src"] if args.reload else None,
    )
