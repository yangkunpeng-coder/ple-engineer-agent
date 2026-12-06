"""Cumulative task-scoped set of tools whose full schemas are exposed."""

from __future__ import annotations

from collections import OrderedDict
from collections.abc import Iterable

from tool_system.discovery.contracts import ToolSelection


class ActiveToolSet:
    """Keep loaded tools available for the rest of the current task.

    Loading is cumulative: ordinary discovery and loading never evict a tool.
    ``reconcile`` is only used after an explicit registry refresh, when a tool
    has been removed from the task's registry.
    """

    def __init__(self) -> None:
        self._selections: OrderedDict[str, ToolSelection] = OrderedDict()

    @property
    def names(self) -> tuple[str, ...]:
        return tuple(self._selections)

    @property
    def selections(self) -> tuple[ToolSelection, ...]:
        return tuple(self._selections.values())

    def __contains__(self, name: str) -> bool:
        return name in self._selections

    def __len__(self) -> int:
        return len(self._selections)

    def get(self, name: str) -> ToolSelection | None:
        return self._selections.get(name)

    def add(self, selection: ToolSelection) -> bool:
        """Add or refine a selection; return True only for a newly active tool."""
        existing = self._selections.get(selection.name)
        if existing is None:
            self._selections[selection.name] = selection
            return True

        # Preserve first-seen order while allowing a later discovery to promote
        # a supporting tool to required and refresh its short rationale.
        role = "required" if "required" in (existing.role, selection.role) else "supporting"
        reason = selection.reason or existing.reason
        self._selections[selection.name] = ToolSelection(
            name=selection.name,
            role=role,
            reason=reason,
        )
        return False

    def reconcile(self, available_names: Iterable[str]) -> tuple[str, ...]:
        """Remove tools no longer present in the registry after an explicit refresh."""
        available = set(available_names)
        removed = tuple(name for name in self._selections if name not in available)
        for name in removed:
            del self._selections[name]
        return removed
