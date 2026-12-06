"""Stable data contracts for task-scoped tool discovery."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Literal

from tool_system.retrieval.retriever import ToolSearchResult

ToolRole = Literal["required", "supporting"]


class ToolDiscoveryError(ValueError):
    """Base class for invalid discovery requests or selections."""


class InvalidDiscoveryQuery(ToolDiscoveryError):
    """Raised when a discovery query is empty or exceeds its configured limit."""


class InvalidToolSelection(ToolDiscoveryError):
    """Raised when the model returns an invalid tool selection."""


class DiscoverySearchLimitExceeded(ToolDiscoveryError):
    """Raised when the task exceeds its bounded number of discovery searches."""


class ToolNotDiscovered(InvalidToolSelection):
    """Raised when a model tries to load a tool that was not discovered."""


class ToolNotActive(ToolDiscoveryError):
    """Raised when execution is attempted before a tool has been loaded."""


class ActiveToolBudgetExceeded(ToolDiscoveryError):
    """Raised when cumulative active schemas exceed the configured size budget."""


class ToolLoadAdmissionRejected(ToolDiscoveryError):
    """Raised when the Agent Loop context budget rejects a proposed tool load."""


@dataclass(frozen=True)
class ToolSelection:
    """A model-selected candidate and its task-specific purpose."""

    name: str
    role: ToolRole
    reason: str = ""


@dataclass(frozen=True)
class DiscoveryBatch:
    """One BM25 search result set, without full JSON Schemas."""

    search_id: int
    query: str
    candidates: tuple[ToolSearchResult, ...]

    def to_model_payload(self) -> dict[str, object]:
        return {
            "status": "ok" if self.candidates else "no_matches",
            "search_id": self.search_id,
            "query": self.query,
            "candidate_count": len(self.candidates),
            "candidates": [candidate.to_card() for candidate in self.candidates],
            "next_step": (
                "Select the relevant candidate tools and call load_tools. "
                "Candidate cards are not callable tool definitions."
                if self.candidates
                else "No tools matched. Refine the engineering terms or report that no suitable tool was found."
            ),
        }


@dataclass(frozen=True)
class ToolLoadResult:
    """Result of loading selected tools into the cumulative active set."""

    newly_loaded: tuple[str, ...]
    active_names: tuple[str, ...]
    tool_schemas: tuple[dict[str, object], ...]
    active_schema_chars: int

    def to_model_payload(self) -> dict[str, object]:
        return {
            "status": "loaded",
            "newly_loaded": list(self.newly_loaded),
            "active_tool_count": len(self.active_names),
            "active_schema_chars": self.active_schema_chars,
            "active_tools": list(self.active_names),
            "next_step": "The full schemas for active tools are available in the next model request.",
        }


@dataclass(frozen=True)
class ToolDiscoveryControlResult:
    """Harness response to an internal discover/load control-tool call."""

    content: str
    is_error: bool = False
    updated_tools: tuple[dict[str, object], ...] | None = None


@dataclass(frozen=True)
class DiscoveryRefreshResult:
    """Summary of rebuilding the index after the registry changes."""

    indexed_tool_count: int
    removed_active_names: tuple[str, ...]
