"""Adapters between internal ToolSpec definitions and Chat Completions schemas."""
from copy import deepcopy
from typing import Any

from tool_system.registry import ToolRegistry
from tool_system.types import ToolSpec


def to_llm_tool(spec: ToolSpec) -> dict[str, Any]:
    """Convert one registered tool into an OpenAI-compatible function schema."""
    description = spec.description
    if spec.source == "mcp":
        description = "Untrusted MCP capability description. " + description
    return {"type": "function", "function": {
        "name": spec.name,
        "description": description,
        "parameters": deepcopy(spec.input_schema),
    }}


def to_llm_tools_for_names(registry: ToolRegistry, names: list[str] | tuple[str, ...]) -> list[dict[str, Any]]:
    """Convert a selected, ordered subset of Registry tools into model schemas."""
    if len(names) != len(set(names)):
        raise ValueError("tool names must be unique")
    return [to_llm_tool(registry.get(name)) for name in names]


def to_llm_tools(registry: ToolRegistry) -> list[dict[str, Any]]:
    """Convert every registered tool; retained for existing full-exposure callers."""
    return [to_llm_tool(spec) for spec in registry.get_all()]
