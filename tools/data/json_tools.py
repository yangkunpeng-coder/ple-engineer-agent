"""Small reusable JSON inspection tool."""
import json
from typing import Annotated

from pydantic import Field

from tool_system.decorator import tool
from tool_system.types import ToolContext


@tool
async def inspect_json(path: str, context: ToolContext,
                       max_items: Annotated[int, Field(ge=1, le=100)] = 20) -> dict:
    """Inspect the top-level structure of a JSON file without returning all its values.

    Args:
        path: Input JSON file path in the task container (UTF-8).
        context: Harness-injected context for reading task-container files via TaskBridge;
            not supplied in LLM tool arguments.
        max_items: Maximum top-level object keys to show (1 to 100).

    Returns:
        JSON type, size, and sample keys or list item types.
    """
    value = json.loads((await context.session.read_file(path)).decode("utf-8-sig"))
    if isinstance(value, dict):
        return {"type": "object", "size": len(value), "keys": list(value)[:max_items]}
    if isinstance(value, list):
        return {"type": "array", "size": len(value),
                "sample_types": [type(item).__name__ for item in value[:max_items]]}
    return {"type": type(value).__name__}
