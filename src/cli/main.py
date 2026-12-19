"""Interactive terminal interface for the Union Budget 2026-2027 RAG app."""

import argparse
import sys

from rich.console import Console
from rich.markdown import Markdown
from rich.panel import Panel
from rich.table import Table

from src.cli.commands import CliSession, HELP_TEXT, handle_command
from src.config.settings import get_settings
from src.graph.workflow import compile_rag_graph, run_rag_turn
from src.retrieval.vector_store import get_vector_store


def _render_result(console: Console, result: dict, *, debug: bool) -> None:
    """Display the assistant answer and source citations."""
    if debug:
        console.print(
            Panel(
                f"Standalone query: {result.get('standalone_query')}\n"
                f"Doc filter: {result.get('effective_doc_filter') or 'all'}",
                title="Debug: Query Analysis",
                border_style="yellow",
            )
        )

    answer = result.get("answer", "")
    console.print(Panel(Markdown(answer), title="Budget 2026-27 Assistant", border_style="green"))

    citations = result.get("citations", [])
    if citations:
        table = Table(title="Sources & Citations")
        table.add_column("#", style="cyan", width=3)
        table.add_column("Document", style="green")
        table.add_column("Page", justify="right", width=5)
        table.add_column("Score", justify="right", width=7)
        table.add_column("Section")
        if debug:
            table.add_column("Snippet")

        for item in citations:
            row = [
                str(item["index"]),
                item["source"],
                str(item["page"]),
                f"{item['score']:.3f}",
                item["section"][:45],
            ]
            if debug:
                row.append(item["snippet"][:110] + "...")
            table.add_row(*row)
        console.print(table)


def _preflight_checks(console: Console) -> bool:
    """Verify GROQ_API_KEY and Chroma index before starting the chat loop."""
    cfg = get_settings()
    if not cfg.groq_api_key or cfg.groq_api_key == "your_groq_api_key_here":
        console.print(
            "[red]GROQ_API_KEY is missing.[/red] Copy [bold].env.example[/bold] to "
            "[bold].env[/bold] and add your Groq API key."
        )
        return False

    if not cfg.chroma_dir.exists():
        console.print(
            "[red]ChromaDB index not found.[/red] Run: "
            "[bold].venv\\Scripts\\python.exe -m src.ingestion.indexer[/bold]"
        )
        return False

    count = get_vector_store(cfg)._collection.count()  # noqa: SLF001
    if count == 0:
        console.print(
            "[red]ChromaDB collection is empty.[/red] Run: "
            "[bold].venv\\Scripts\\python.exe -m src.ingestion.indexer[/bold]"
        )
        return False

    console.print(
        f"[dim]Loaded {count} indexed chunks | Model: {cfg.groq_model} | "
        f"Embeddings: {cfg.embedding_model}[/dim]"
    )
    return True


def main() -> int:
    parser = argparse.ArgumentParser(description="Union Budget 2026-2027 Terminal RAG CLI")
    parser.add_argument("--once", type=str, default=None, help="Run a single question and exit.")
    parser.add_argument("--thread", type=str, default=None, help="Initial thread ID.")
    parser.add_argument("--debug", action="store_true", help="Enable debug output.")
    args = parser.parse_args()

    console = Console()
    if not _preflight_checks(console):
        return 1

    graph = compile_rag_graph()
    session = CliSession(debug=args.debug)
    if args.thread:
        session.thread_id = args.thread

    if args.once:
        result = run_rag_turn(
            graph,
            question=args.once,
            thread_id=session.thread_id,
            doc_filter=session.doc_filter,
        )
        _render_result(console, result, debug=session.debug)
        return 0

    console.print(
        Panel(
            "India Union Budget 2026-2027 RAG Terminal\n"
            f"Thread: [bold]{session.thread_id}[/bold] (MemorySaver active)\n\n"
            + HELP_TEXT,
            title="Welcome",
            border_style="cyan",
        )
    )

    while True:
        try:
            user_input = console.input(f"\n[bold cyan]({session.thread_id})>[/bold cyan] ").strip()
        except (EOFError, KeyboardInterrupt):
            console.print("\n[dim]Goodbye.[/dim]")
            break

        if not user_input:
            continue
        if user_input.startswith("/"):
            if not handle_command(user_input, session, console=console, graph=graph):
                console.print("[dim]Goodbye.[/dim]")
                break
            continue

        result = run_rag_turn(
            graph,
            question=user_input,
            thread_id=session.thread_id,
            doc_filter=session.doc_filter,
        )
        _render_result(console, result, debug=session.debug)

    return 0


if __name__ == "__main__":
    sys.exit(main())
