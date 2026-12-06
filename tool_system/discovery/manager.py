"""Task-scoped orchestration for BM25 discovery, LLM selection and schema loading."""

from __future__ import annotations

import json
from collections import OrderedDict
from collections.abc import Callable, Iterable, Mapping
from copy import deepcopy
from dataclasses import dataclass
from typing import Any

from tool_system.discovery.active import ActiveToolSet
from tool_system.discovery.contracts import (
    DiscoveryBatch,
    ActiveToolBudgetExceeded,
    DiscoveryRefreshResult,
    DiscoverySearchLimitExceeded,
    InvalidDiscoveryQuery,
    InvalidToolSelection,
    ToolDiscoveryControlResult,
    ToolDiscoveryError,
    ToolLoadResult,
    ToolNotActive,
    ToolNotDiscovered,
    ToolSelection,
)
from tool_system.discovery.tools import (
    DISCOVER_TOOLS_NAME,
    DISCOVERY_CONTROL_TOOL_NAMES,
    LOAD_TOOLS_NAME,
    discovery_control_tools,
)
from tool_system.executor import ToolExecutor
from tool_system.llm_adapter import to_llm_tool
from tool_system.registry import ToolRegistry
from tool_system.retrieval.retriever import IndexMode, ToolRetriever, ToolSearchResult
from tool_system.types import ToolResult


@dataclass(frozen=True)
class ToolDiscoveryConfig:
    """Bounded settings for one task's tool discovery session."""

    top_k: int = 10
    index_mode: IndexMode = "enriched"
    k1: float = 1.5
    b: float = 0.75
    delta: float = 0.5
    max_query_chars: int = 2000
    max_searches: int = 20
    max_selected_per_load: int = 10
    max_reason_chars: int = 500
    max_active_schema_chars: int = 100_000

    def __post_init__(self) -> None:
        if type(self.top_k) is not int or not 1 <= self.top_k <= 50:
            raise ValueError("top_k must be an integer between 1 and 50")
        if self.index_mode not in ("name_description", "enriched"):
            raise ValueError(f"unsupported index_mode: {self.index_mode}")
        if type(self.max_query_chars) is not int or self.max_query_chars < 1:
            raise ValueError("max_query_chars must be a positive integer")
        if type(self.max_searches) is not int or not 1 <= self.max_searches <= 100:
            raise ValueError("max_searches must be an integer between 1 and 100")
        if type(self.max_selected_per_load) is not int or not 1 <= self.max_selected_per_load <= 10:
            raise ValueError("max_selected_per_load must be an integer between 1 and 10")
        if type(self.max_reason_chars) is not int or self.max_reason_chars < 0:
            raise ValueError("max_reason_chars must be a non-negative integer")
        if type(self.max_active_schema_chars) is not int or self.max_active_schema_chars < 1:
            raise ValueError("max_active_schema_chars must be a positive integer")


class ToolDiscoveryManager:
    """Own the retrieval and active-tool state for one task run.

    Construct this only after the task's Python and MCP tools have been
    registered. Harness-selected always-on tools are seeded into the active set.
    ``discover`` returns lightweight cards; ``load`` resolves the model's
    selection against the discovered pool and returns complete schemas. The
    active set is cumulative until the manager is discarded or explicitly
    reconciled after a registry refresh.
    """

    def __init__(
        self,
        registry: ToolRegistry,
        config: ToolDiscoveryConfig | None = None,
        *,
        always_on_tool_names: Iterable[str] = (),
    ) -> None:
        self.registry = registry
        self.config = config or ToolDiscoveryConfig()
        collisions = DISCOVERY_CONTROL_TOOL_NAMES.intersection(registry.list_names())
        if collisions:
            raise ValueError(
                "Registry tool names conflict with Discovery control tools: "
                + ", ".join(sorted(collisions))
            )
        self.active_tools = ActiveToolSet()
        if isinstance(always_on_tool_names, str):
            raise ValueError("always_on_tool_names must be an iterable of names, not one string")
        names = tuple(always_on_tool_names)
        if any(
            not isinstance(name, str) or not name.strip() or name != name.strip()
            for name in names
        ):
            raise ValueError("always-on tool names must be non-empty, trimmed strings")
        if len(names) != len(set(names)):
            raise ValueError("always_on_tool_names must be unique")
        for name in names:
            try:
                self.registry.get(name)
            except LookupError:
                raise ValueError(f"always-on tool is not registered: {name}") from None
            self.active_tools.add(ToolSelection(name=name, role="required", reason="Always-on Harness capability."))
        self._always_on_tool_names = names
        initial_schemas = [to_llm_tool(self.registry.get(name)) for name in self.active_tools.names]
        initial_chars = self._schema_chars(initial_schemas)
        if initial_chars > self.config.max_active_schema_chars:
            raise ValueError(
                "always-on tool schemas exceed max_active_schema_chars "
                f"({initial_chars} > {self.config.max_active_schema_chars})"
            )
        self._retriever = self._build_retriever()
        self._discovered: OrderedDict[str, ToolSearchResult] = OrderedDict()
        self._search_id = 0

    def _build_retriever(self) -> ToolRetriever:
        return ToolRetriever.from_registry(
            self.registry,
            mode=self.config.index_mode,
            k1=self.config.k1,
            b=self.config.b,
            delta=self.config.delta,
        )

    @property
    def indexed_tool_count(self) -> int:
        return self._retriever.tool_count

    @property
    def active_tool_names(self) -> tuple[str, ...]:
        return self.active_tools.names

    @property
    def discovered_tool_names(self) -> tuple[str, ...]:
        return tuple(self._discovered)

    @property
    def always_on_tool_names(self) -> tuple[str, ...]:
        return self._always_on_tool_names

    @property
    def active_schema_chars(self) -> int:
        schemas = [to_llm_tool(self.registry.get(name)) for name in self.active_tools.names]
        return self._schema_chars(schemas)

    @staticmethod
    def _schema_chars(schemas: list[dict[str, Any]]) -> int:
        return len(json.dumps(schemas, ensure_ascii=False, separators=(",", ":")))

    def discover(self, query: str) -> DiscoveryBatch:
        """Run BM25 and add returned candidates to the task's discovered pool."""
        if not isinstance(query, str) or not query.strip():
            raise InvalidDiscoveryQuery("query must be a non-empty string")
        query = query.strip()
        if len(query) > self.config.max_query_chars:
            raise InvalidDiscoveryQuery(
                f"query exceeds the {self.config.max_query_chars}-character limit"
            )

        if self._search_id >= self.config.max_searches:
            raise DiscoverySearchLimitExceeded(
                f"task discovery search limit reached ({self.config.max_searches})"
            )
        results = self._retriever.search(query, top_k=self.config.top_k)
        self._search_id += 1
        for result in results:
            self._discovered[result.name] = result

        return DiscoveryBatch(
            search_id=self._search_id,
            query=query,
            candidates=tuple(results),
        )

    def _parse_selections(self, raw: object) -> list[ToolSelection]:
        if not isinstance(raw, list) or not raw:
            raise InvalidToolSelection("tools must be a non-empty array")
        if len(raw) > self.config.max_selected_per_load:
            raise InvalidToolSelection(
                f"at most {self.config.max_selected_per_load} tools may be loaded in one request"
            )

        parsed: list[ToolSelection] = []
        seen: set[str] = set()
        for index, item in enumerate(raw):
            if isinstance(item, ToolSelection):
                selection = item
                if not isinstance(selection.name, str) or not selection.name.strip() or len(selection.name) > 64:
                    raise InvalidToolSelection(f"tools[{index}].name must be a non-empty tool name")
                if not isinstance(selection.reason, str) or len(selection.reason) > self.config.max_reason_chars:
                    raise InvalidToolSelection(f"tools[{index}].reason is invalid")
                selection = ToolSelection(
                    name=selection.name.strip(),
                    role=selection.role,
                    reason=selection.reason.strip(),
                )
            elif isinstance(item, Mapping):
                unknown_fields = set(item) - {"name", "role", "reason"}
                if unknown_fields:
                    labels = sorted(str(field) for field in unknown_fields)
                    raise InvalidToolSelection(
                        f"tools[{index}] contains unsupported fields: {labels}"
                    )
                name = item.get("name")
                role = item.get("role")
                reason = item.get("reason", "")
                if not isinstance(name, str) or not name.strip() or len(name) > 64:
                    raise InvalidToolSelection(f"tools[{index}].name must be a non-empty tool name")
                if role not in ("required", "supporting"):
                    raise InvalidToolSelection(
                        f"tools[{index}].role must be 'required' or 'supporting'"
                    )
                if not isinstance(reason, str) or len(reason) > self.config.max_reason_chars:
                    raise InvalidToolSelection(
                        f"tools[{index}].reason must be a string no longer than "
                        f"{self.config.max_reason_chars} characters"
                    )
                selection = ToolSelection(name=name.strip(), role=role, reason=reason.strip())
            else:
                raise InvalidToolSelection(f"tools[{index}] must be an object")

            if selection.name in seen:
                raise InvalidToolSelection(f"duplicate selected tool: {selection.name}")
            seen.add(selection.name)
            if selection.role not in ("required", "supporting"):
                raise InvalidToolSelection(f"invalid role for {selection.name}: {selection.role!r}")
            if not isinstance(selection.reason, str) or len(selection.reason) > self.config.max_reason_chars:
                raise InvalidToolSelection(f"invalid reason for {selection.name}")
            parsed.append(selection)
        return parsed

    def load(
        self,
        raw_selections: object,
        *,
        admission_check: Callable[[list[dict[str, Any]], str], None] | None = None,
        extra_control_tools: Iterable[dict[str, Any]] = (),
    ) -> ToolLoadResult:
        """Validate selected candidates and expose their complete schemas.

        Validation is atomic: if any new name was not discovered or no longer
        exists in the registry, no selection in this request is activated.
        An optional admission callback can reject the proposed next model request
        before the Active Tool Set is committed. Previously active tools may be
        re-selected idempotently.
        """
        selections = self._parse_selections(raw_selections)
        unknown = [
            selection.name
            for selection in selections
            if selection.name not in self._discovered and selection.name not in self.active_tools
        ]
        if unknown:
            raise ToolNotDiscovered(
                "tools must be selected from discovered candidate cards; "
                f"not discovered: {', '.join(unknown)}"
            )

        missing = []
        for selection in selections:
            try:
                self.registry.get(selection.name)
            except LookupError:
                missing.append(selection.name)
        if missing:
            raise ToolNotDiscovered(
                "selected tools are no longer registered; refresh discovery and search again: "
                + ", ".join(missing)
            )

        proposed_names = list(self.active_tools.names)
        proposed_names.extend(
            selection.name for selection in selections if selection.name not in self.active_tools
        )
        proposed_schemas = [to_llm_tool(self.registry.get(name)) for name in proposed_names]
        schema_chars = self._schema_chars(proposed_schemas)
        if schema_chars > self.config.max_active_schema_chars:
            raise ActiveToolBudgetExceeded(
                "loading these tools would exceed the cumulative active schema budget "
                f"({schema_chars} > {self.config.max_active_schema_chars} characters); "
                "select fewer or smaller candidate tools"
            )

        newly_loaded = tuple(
            selection.name for selection in selections if selection.name not in self.active_tools
        )
        proposed_model_tools = self._model_tools_for_names(
            proposed_names, extra_control_tools=extra_control_tools
        )
        result = ToolLoadResult(
            newly_loaded=newly_loaded,
            active_names=tuple(proposed_names),
            tool_schemas=tuple(proposed_schemas),
            active_schema_chars=schema_chars,
        )
        result_content = json.dumps(result.to_model_payload(), ensure_ascii=False)

        # The caller can check the complete next request (history + controls +
        # proposed active schemas + this tool result) before state is committed.
        # A rejected admission therefore leaves ActiveToolSet unchanged.
        if admission_check is not None:
            admission_check(proposed_model_tools, result_content)

        for selection in selections:
            self.active_tools.add(selection)
        return result

    def refresh(self) -> DiscoveryRefreshResult:
        """Rebuild the index after the owning task registry has changed."""
        collisions = DISCOVERY_CONTROL_TOOL_NAMES.intersection(self.registry.list_names())
        if collisions:
            raise ValueError(
                "Registry tool names conflict with Discovery control tools: "
                + ", ".join(sorted(collisions))
            )
        self._retriever = self._build_retriever()
        self._discovered.clear()
        available_names = self.registry.list_names()
        removed = self.active_tools.reconcile(available_names)
        available = set(available_names)
        self._always_on_tool_names = tuple(
            name for name in self._always_on_tool_names if name in available
        )
        return DiscoveryRefreshResult(
            indexed_tool_count=self._retriever.tool_count,
            removed_active_names=removed,
        )

    def validate_execution(self, name: str) -> None:
        """Raise if a model attempts to execute a registered but unloaded tool."""
        if name not in self.active_tools:
            raise ToolNotActive(
                f"tool {name!r} is not active; discover it and load it before execution"
            )
        # Also fail closed if the registry changed without a corresponding refresh.
        try:
            self.registry.get(name)
        except LookupError:
            raise ToolNotActive(
                f"tool {name!r} is no longer registered; refresh the discovery manager"
            ) from None

    async def execute_active(
        self,
        executor: ToolExecutor,
        name: str,
        arguments: object,
    ) -> ToolResult:
        """Execute only an active tool; used by the Execution Agent Loop."""
        if executor.registry is not self.registry:
            raise ValueError("ToolExecutor must use the same task-scoped ToolRegistry")
        try:
            self.validate_execution(name)
        except ToolNotActive as exc:
            return ToolResult(False, str(exc))
        return await executor.execute(name, arguments)

    def _model_tools_for_names(
        self,
        active_names: Iterable[str],
        *,
        extra_control_tools: Iterable[dict[str, Any]] = (),
    ) -> list[dict[str, Any]]:
        controls = discovery_control_tools(max_selected_tools=self.config.max_selected_per_load)
        controls.extend(deepcopy(tool) for tool in extra_control_tools)
        active = [to_llm_tool(self.registry.get(name)) for name in active_names]
        names: list[str] = []
        for tool in (*controls, *active):
            function = tool.get("function")
            name = function.get("name") if isinstance(function, dict) else None
            if not isinstance(name, str) or not name:
                raise ValueError("every model tool must contain function.name")
            names.append(name)
        if len(names) != len(set(names)):
            raise ValueError("duplicate model tool names in discovery/control/active tool set")
        return controls + active

    def model_tools(
        self,
        *,
        extra_control_tools: Iterable[dict[str, Any]] = (),
    ) -> list[dict[str, Any]]:
        """Return discovery controls plus complete schemas for active tools.

        The caller may supply other Harness controls (for example update_plan).
        This method does not mutate ToolRegistry or the engineering Tool Catalog.
        """
        return self._model_tools_for_names(
            self.active_tools.names, extra_control_tools=extra_control_tools
        )

    def handle_control_call(
        self,
        name: str,
        arguments: object,
        *,
        extra_control_tools: Iterable[dict[str, Any]] = (),
        admission_check: Callable[[list[dict[str, Any]], str], None] | None = None,
    ) -> ToolDiscoveryControlResult:
        """Handle discover_tools/load_tools without registering them as tools."""
        if not isinstance(arguments, dict):
            return ToolDiscoveryControlResult(
                content=json.dumps({"status": "error", "error": "arguments must be an object"}),
                is_error=True,
            )
        extra_control_tools = tuple(deepcopy(tool) for tool in extra_control_tools)

        try:
            if name == DISCOVER_TOOLS_NAME:
                unknown = set(arguments) - {"query"}
                if unknown:
                    labels = sorted(str(field) for field in unknown)
                    raise InvalidToolSelection(f"discover_tools contains unsupported fields: {labels}")
                batch = self.discover(arguments.get("query"))
                payload = batch.to_model_payload()
                return ToolDiscoveryControlResult(
                    content=json.dumps(payload, ensure_ascii=False),
                )
            if name == LOAD_TOOLS_NAME:
                unknown = set(arguments) - {"tools"}
                if unknown:
                    labels = sorted(str(field) for field in unknown)
                    raise InvalidToolSelection(f"load_tools contains unsupported fields: {labels}")
                result = self.load(
                    arguments.get("tools"),
                    admission_check=admission_check,
                    extra_control_tools=extra_control_tools,
                )
                payload = result.to_model_payload()
                return ToolDiscoveryControlResult(
                    content=json.dumps(payload, ensure_ascii=False),
                    updated_tools=tuple(self.model_tools(extra_control_tools=extra_control_tools)),
                )
        except ToolDiscoveryError as exc:
            return ToolDiscoveryControlResult(
                content=json.dumps({"status": "error", "error": str(exc)}, ensure_ascii=False),
                is_error=True,
            )

        return ToolDiscoveryControlResult(
            content=json.dumps({"status": "error", "error": f"unknown discovery control: {name}"}),
            is_error=True,
        )
