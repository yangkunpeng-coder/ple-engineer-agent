"""Internal tool contracts, independent of the model API."""
from dataclasses import dataclass, field
from typing import Any, Literal, Protocol
from collections.abc import Callable

from pydantic import BaseModel

from memory_system.store import MemoryStore
from runtime_deadline import Deadline


class ToolSession(Protocol):
    """Structural contract for operations used by registered Python tools.

    TaskBridge Session implements this contract; test doubles need only
    implement the same interface, without opening a WebSocket.
    """

    async def exec(self, command: str, /) -> dict[str, Any]: ...
    async def read_file(self, path: str, /) -> bytes: ...
    async def write_file(self, path: str, data: bytes | str, /) -> int: ...
    async def log(self, text: str, /) -> None: ...


@dataclass(frozen=True)
class ToolContext:
    """Task dependencies supplied by the harness, never model arguments."""
    session: ToolSession
    memory: MemoryStore | None = None
    deadline: Deadline | None = None
    read_only: bool = False


@dataclass(frozen=True)
class ToolSpec:
    name: str
    description: str
    input_schema: dict[str, Any]
    source: Literal["python", "mcp"]
    handler: Callable[..., Any] | None = None
    input_model: type[BaseModel] | None = None
    context_parameter: str | None = None
    metadata: dict[str, Any] = field(default_factory=dict)


@dataclass(frozen=True)
class ToolResult:
    ok: bool
    content: str
    truncated: bool = False
    status: Literal["timeout", "outcome_unknown", "budget_exhausted"] | None = None

    def to_text(self) -> str:
        return self.content if self.ok else f"error: {self.content}"
