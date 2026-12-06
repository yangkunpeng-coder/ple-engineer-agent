"""Per-task registry; no mutable global registry."""
import re

from tool_system.errors import ToolDefinitionError, ToolNotFoundError
from tool_system.types import ToolSpec


class ToolRegistry:
    def __init__(self) -> None:
        self._tools: dict[str, ToolSpec] = {}

    def register(self, spec: ToolSpec) -> None:
        if not isinstance(spec.name, str) or not re.fullmatch(r"[A-Za-z0-9_-]{1,64}", spec.name):
            raise ToolDefinitionError(f"invalid tool name: {spec.name!r}")
        if spec.name in self._tools:
            raise ToolDefinitionError(f"duplicate tool name: {spec.name}")
        if not spec.description.strip() or spec.input_schema.get("type") != "object":
            raise ToolDefinitionError(f"invalid definition: {spec.name}")
        if spec.source == "python" and (spec.handler is None or spec.input_model is None):
            raise ToolDefinitionError(f"missing Python handler/model: {spec.name}")
        if spec.source == "mcp" and not {"client", "original_name", "validator"} <= spec.metadata.keys():
            raise ToolDefinitionError(f"missing MCP metadata: {spec.name}")
        if spec.source not in ("python", "mcp"):
            raise ToolDefinitionError(f"unknown tool source: {spec.source}")
        self._tools[spec.name] = spec

    def unregister(self, name: str) -> ToolSpec:
        """Remove and return a registered tool definition by exact name."""
        try:
            return self._tools.pop(name)
        except KeyError:
            raise ToolNotFoundError(f"no tool named {name}") from None

    def get(self, name: str) -> ToolSpec:
        try:
            return self._tools[name]
        except KeyError:
            raise ToolNotFoundError(f"no tool named {name}") from None

    def get_all(self) -> list[ToolSpec]:
        return list(self._tools.values())

    def list_names(self) -> list[str]:
        return list(self._tools)
