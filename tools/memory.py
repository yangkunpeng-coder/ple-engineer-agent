"""Expose bounded local working memory through the existing tool system."""
from memory_system.store import HARD_LIMIT_BYTES, SOFT_LIMIT_BYTES, MemoryStoreError
from tool_system.decorator import tool
from tool_system.types import ToolContext, ToolResult


def _saved(size: int) -> ToolResult:
    message = f"Memory saved ({size}/{HARD_LIMIT_BYTES} UTF-8 bytes)."
    if size >= SOFT_LIMIT_BYTES:
        message += " Consolidate outdated or redundant notes when useful; keep key evidence and state."
    return ToolResult(True, message)


@tool
def memory_read(context: ToolContext) -> ToolResult:
    """Read the current task's complete working memory before repeating work or after context loss.

    Args:
        context: Harness-injected local memory store, not a model argument.

    Returns:
        Complete Markdown memory or a controlled error.
    """
    if context.memory is None:
        return ToolResult(False, "memory is not initialized for this task")
    return ToolResult(True, context.memory.read())


@tool
def memory_write(content: str, context: ToolContext) -> ToolResult:
    """Rewrite or consolidate current task memory, preserving important evidence and state.

    Args:
        content: Full Markdown with # MEMORY and exactly three ordered H2 sections
            TASK, KNOWLEDGE, STATE. Maximum 16384 UTF-8 bytes. Use deeper subheadings.
        context: Harness-injected local memory store, not a model argument.

    Returns:
        Save confirmation with size and optional consolidation reminder, or an error.
    """
    if context.memory is None:
        return ToolResult(False, "memory is not initialized for this task")
    try:
        return _saved(context.memory.write(content))
    except MemoryStoreError as exc:
        return ToolResult(False, str(exc))


@tool
def memory_update(old_str: str, new_str: str, context: ToolContext) -> ToolResult:
    """Update important facts, decisions or progress by replacing one unique exact memory excerpt.

    Args:
        old_str: Nonempty exact text from current memory, matching once only.
        new_str: Replacement text; empty deletes the excerpt. Preserve main headings.
        context: Harness-injected local memory store, not a model argument.

    Returns:
        Save confirmation with size and optional consolidation reminder, or an error.
    """
    if context.memory is None:
        return ToolResult(False, "memory is not initialized for this task")
    try:
        return _saved(context.memory.update(old_str, new_str))
    except MemoryStoreError as exc:
        return ToolResult(False, str(exc))
