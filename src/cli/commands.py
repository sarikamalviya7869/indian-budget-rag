"""Slash-command handling for the terminal Budget 2026-2027 RAG CLI."""

from dataclasses import dataclass, field
import uuid

from rich.console import Console
from rich.table import Table

from src.config.sources import BUDGET_SOURCES, VALID_DOC_TYPES


@dataclass
class CliSession:
    """Mutable terminal session configuration."""

    thread_id: str = field(default_factory=lambda: f"cli-{uuid.uuid4().hex[:8]}")
    doc_filter: str | None = None
    debug: bool = False


HELP_TEXT = """Available commands:
  /help                  Show this help message
  /new                   Start a fresh conversation thread (new MemorySaver thread_id)
  /thread <id>           Switch to an existing or custom thread ID
  /filter <type|all>     Restrict retrieval (speech, tax_memo, budget_glance, frbm, or all)
  /sources               List indexed Union Budget 2026-2027 PDFs
  /history               Show messages stored in the current thread
  /debug                 Toggle printing rewritten query and retrieved chunk snippets
  /exit (or /quit)       Exit the terminal chat"""


def print_sources(console: Console) -> None:
    """Render configured Budget PDF sources as a table."""
    table = Table(title="Union Budget 2026-2027 Sources")
    table.add_column("doc_type", style="cyan")
    table.add_column("Filename", style="green")
    table.add_column("Title")
    for doc in BUDGET_SOURCES:
        table.add_row(doc.doc_type, doc.filename, doc.title)
    console.print(table)


def print_history(console: Console, graph, thread_id: str) -> None:
    """Print conversation messages saved in MemorySaver for thread_id."""
    snapshot = graph.get_state({"configurable": {"thread_id": thread_id}})
    messages = snapshot.values.get("messages", []) if snapshot and snapshot.values else []
    if not messages:
        console.print(f"[dim]No messages recorded yet for thread '{thread_id}'.[/dim]")
        return

    for msg in messages:
        role = getattr(msg, "type", "message").upper()
        style = "bold cyan" if role == "HUMAN" else "bold green"
        console.print(f"[{style}]{role}:[/{style}] {msg.content}\n")


def handle_command(
    raw_input: str,
    session: CliSession,
    *,
    console: Console,
    graph,
) -> bool:
    """Handle a slash command. Returns False if the user wants to exit."""
    parts = raw_input.strip().split(maxsplit=1)
    cmd = parts[0].lower()
    arg = parts[1].strip() if len(parts) > 1 else ""

    if cmd in ("/exit", "/quit"):
        return False
    if cmd == "/help":
        console.print(HELP_TEXT)
    elif cmd == "/new":
        session.thread_id = f"cli-{uuid.uuid4().hex[:8]}"
        console.print(f"[green]Started new thread:[/green] {session.thread_id}")
    elif cmd == "/thread":
        if not arg:
            console.print(f"Current thread: [bold]{session.thread_id}[/bold]")
        else:
            session.thread_id = arg
            console.print(f"[green]Switched to thread:[/green] {session.thread_id}")
    elif cmd == "/filter":
        if not arg or arg.lower() == "all":
            session.doc_filter = None
            console.print("[green]Document filter cleared (searching all PDFs).[/green]")
        elif arg in VALID_DOC_TYPES:
            session.doc_filter = arg
            console.print(f"[green]Document filter set to:[/green] {arg}")
        else:
            valid = ", ".join(VALID_DOC_TYPES)
            console.print(f"[red]Invalid filter '{arg}'. Choose from: {valid}, all[/red]")
    elif cmd == "/sources":
        print_sources(console)
    elif cmd == "/history":
        print_history(console, graph, session.thread_id)
    elif cmd == "/debug":
        session.debug = not session.debug
        state_str = "ON" if session.debug else "OFF"
        console.print(f"[yellow]Debug mode {state_str}.[/yellow]")
    else:
        console.print(f"[red]Unknown command '{cmd}'. Type /help for options.[/red]")
    return True
