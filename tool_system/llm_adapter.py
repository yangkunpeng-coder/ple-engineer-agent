"""Current Minimal Agent uses OpenAI-compatible Chat Completions."""
from copy import deepcopy
from typing import Any

from tool_system.registry import ToolRegistry


def to_llm_tools(registry: ToolRegistry) -> list[dict[str, Any]]:
    return [
        {"type": "function", "function": {
            "name": spec.name,
            "description": spec.description,
            "parameters": deepcopy(spec.input_schema),
        }}
        for spec in registry.get_all()
    ]
