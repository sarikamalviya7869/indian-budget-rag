"""LangGraph checkpointer factory (MemorySaver now; swappable to DB later)."""

from langgraph.checkpoint.memory import MemorySaver


def get_checkpointer() -> MemorySaver:
    """Return the conversation checkpointer.

    Phase 2 uses in-memory MemorySaver keyed by thread_id.
    In Part B / Phase 5, swap this factory to SqliteSaver or PostgresSaver.
    """
    return MemorySaver()
