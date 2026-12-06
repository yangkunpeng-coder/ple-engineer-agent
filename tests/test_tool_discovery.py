from __future__ import annotations

import json
import unittest
from typing import Any

from pydantic import BaseModel

from tool_system.discovery import (
    ActiveToolBudgetExceeded,
    DISCOVER_TOOLS_NAME,
    DISCOVERY_CONTROL_TOOL_NAMES,
    DISCOVERY_INSTRUCTIONS,
    LOAD_TOOLS_NAME,
    DiscoverySearchLimitExceeded,
    InvalidDiscoveryQuery,
    InvalidToolSelection,
    ToolDiscoveryConfig,
    ToolDiscoveryManager,
    ToolLoadAdmissionRejected,
    ToolNotActive,
    ToolNotDiscovered,
    ToolSelection,
    discovery_control_tools,
)
from tool_system.llm_adapter import to_llm_tools, to_llm_tools_for_names
from tool_system.registry import ToolRegistry
from tool_system.types import ToolResult, ToolSpec


def make_spec(
    name: str,
    description: str,
    *,
    module: str,
    properties: dict[str, Any] | None = None,
) -> ToolSpec:
    return ToolSpec(
        name=name,
        description=description,
        input_schema={"type": "object", "properties": properties or {}},
        source="python",
        handler=lambda **_: None,
        input_model=BaseModel,
        metadata={"module": module, "returns": f"Result from {name}."},
    )


def make_registry() -> ToolRegistry:
    registry = ToolRegistry()
    registry.register(make_spec(
        "calculate_pipe_hydraulics",
        "Calculate pipe flow velocity, pressure loss and hydraulic properties.",
        module="tools.engineering.hydraulics",
        properties={
            "flow_rate_gpm": {"type": "number", "description": "Water flow rate in gallons per minute."},
            "pipe_diameter_in": {"type": "number", "description": "Internal pipe diameter in inches."},
        },
    ))
    registry.register(make_spec(
        "screen_cable_candidates",
        "Screen electrical cable candidates for ampacity and voltage drop.",
        module="tools.engineering.electrical",
        properties={
            "design_current_a": {"type": "number", "description": "Design current in amperes."},
            "voltage_v": {"type": "number", "description": "Nominal circuit voltage."},
        },
    ))
    registry.register(make_spec(
        "check_cooling_water_cycles",
        "Check cooling water concentration cycles and water chemistry limits.",
        module="tools.engineering.cooling_chemistry",
        properties={
            "makeup_water": {"type": "number", "description": "Makeup water dissolved solids concentration."},
        },
    ))
    return registry


class ToolDiscoveryConfigTests(unittest.TestCase):
    def test_default_configuration_is_bounded_and_uses_enriched_index(self) -> None:
        config = ToolDiscoveryConfig()
        self.assertEqual(config.top_k, 10)
        self.assertEqual(config.index_mode, "enriched")
        self.assertEqual(config.max_searches, 20)
        self.assertEqual(config.max_selected_per_load, 10)
        self.assertEqual(config.max_active_schema_chars, 100_000)

    def test_invalid_bounds_are_rejected(self) -> None:
        for kwargs in (
            {"top_k": 0},
            {"top_k": 51},
            {"max_query_chars": 0},
            {"max_searches": 0},
            {"max_selected_per_load": 11},
        ):
            with self.subTest(kwargs=kwargs), self.assertRaises(ValueError):
                ToolDiscoveryConfig(**kwargs)


class DiscoveryControlSchemaTests(unittest.TestCase):
    def test_two_control_tools_are_model_facing_but_not_registry_tools(self) -> None:
        schemas = discovery_control_tools()
        self.assertEqual(
            {schema["function"]["name"] for schema in schemas},
            {DISCOVER_TOOLS_NAME, LOAD_TOOLS_NAME},
        )
        self.assertEqual(DISCOVERY_CONTROL_TOOL_NAMES, {DISCOVER_TOOLS_NAME, LOAD_TOOLS_NAME})
        self.assertIn("required", DISCOVERY_INSTRUCTIONS)
        self.assertIn("cumulatively", DISCOVERY_INSTRUCTIONS)

    def test_control_schema_uses_configured_selection_limit(self) -> None:
        manager = ToolDiscoveryManager(
            make_registry(),
            ToolDiscoveryConfig(max_selected_per_load=4),
        )
        tools_schema = next(
            tool for tool in manager.model_tools() if tool["function"]["name"] == LOAD_TOOLS_NAME
        )
        self.assertEqual(
            tools_schema["function"]["parameters"]["properties"]["tools"]["maxItems"],
            4,
        )

    def test_control_schemas_are_fresh_copies(self) -> None:
        first = discovery_control_tools()
        first[0]["function"]["description"] = "mutated"
        second = discovery_control_tools()
        self.assertNotEqual(second[0]["function"]["description"], "mutated")


class ToolDiscoveryManagerTests(unittest.TestCase):
    def setUp(self) -> None:
        self.registry = make_registry()
        self.manager = ToolDiscoveryManager(self.registry)

    def test_registry_cannot_shadow_discovery_control_names(self) -> None:
        registry = ToolRegistry()
        registry.register(make_spec(
            DISCOVER_TOOLS_NAME,
            "Conflicting tool name.",
            module="tools.example",
        ))
        with self.assertRaises(ValueError):
            ToolDiscoveryManager(registry)

    def test_initial_model_tools_only_expose_controls(self) -> None:
        model_tools = self.manager.model_tools()
        self.assertEqual(
            {tool["function"]["name"] for tool in model_tools},
            {DISCOVER_TOOLS_NAME, LOAD_TOOLS_NAME},
        )
        self.assertEqual(self.manager.active_tool_names, ())
        self.assertFalse(DISCOVERY_CONTROL_TOOL_NAMES.intersection(self.registry.list_names()))

    def test_always_on_tools_are_exposed_without_discovery(self) -> None:
        manager = ToolDiscoveryManager(
            self.registry,
            always_on_tool_names=("calculate_pipe_hydraulics",),
        )
        names = [tool["function"]["name"] for tool in manager.model_tools()]
        self.assertEqual(
            names,
            ["discover_tools", "load_tools", "calculate_pipe_hydraulics"],
        )
        self.assertEqual(manager.always_on_tool_names, ("calculate_pipe_hydraulics",))

    def test_invalid_always_on_tool_names_are_rejected(self) -> None:
        with self.assertRaises(ValueError):
            ToolDiscoveryManager(self.registry, always_on_tool_names=("missing_tool",))
        with self.assertRaises(ValueError):
            ToolDiscoveryManager(
                self.registry,
                always_on_tool_names=("calculate_pipe_hydraulics", "calculate_pipe_hydraulics"),
            )

    def test_discovery_returns_bounded_cards_without_full_schema(self) -> None:
        batch = self.manager.discover("pipe flow pressure loss internal diameter")
        self.assertTrue(batch.candidates)
        self.assertEqual(batch.candidates[0].name, "calculate_pipe_hydraulics")
        payload = batch.to_model_payload()
        self.assertEqual(payload["status"], "ok")
        self.assertLessEqual(payload["candidate_count"], 10)
        card = payload["candidates"][0]
        self.assertIn("parameters", card)
        self.assertNotIn("input_schema", card)
        self.assertNotIn("properties", card)
        self.assertNotIn("score", card)

    def test_discovery_no_match_is_explicit(self) -> None:
        batch = self.manager.discover("unrelated astrophysics telescope orbit")
        self.assertEqual(batch.candidates, ())
        self.assertEqual(batch.to_model_payload()["status"], "no_matches")

    def test_discovery_search_count_is_bounded(self) -> None:
        manager = ToolDiscoveryManager(self.registry, ToolDiscoveryConfig(max_searches=2))
        manager.discover("pipe flow pressure loss")
        manager.discover("cable ampacity voltage drop")
        with self.assertRaises(DiscoverySearchLimitExceeded):
            manager.discover("cooling water chemistry cycles")

    def test_invalid_queries_are_rejected(self) -> None:
        with self.assertRaises(InvalidDiscoveryQuery):
            self.manager.discover("  ")
        with self.assertRaises(InvalidDiscoveryQuery):
            self.manager.discover("x" * 2001)

    def test_load_requires_a_discovered_candidate(self) -> None:
        with self.assertRaises(ToolNotDiscovered):
            self.manager.load([{"name": "calculate_pipe_hydraulics", "role": "required"}])
        self.assertEqual(self.manager.active_tool_names, ())

    def test_load_is_atomic_when_one_selection_was_not_discovered(self) -> None:
        self.manager.discover("pipe flow pressure loss")
        with self.assertRaises(ToolNotDiscovered):
            self.manager.load([
                {"name": "calculate_pipe_hydraulics", "role": "required"},
                {"name": "screen_cable_candidates", "role": "required"},
            ])
        self.assertEqual(self.manager.active_tool_names, ())

    def test_context_admission_runs_before_active_set_commit(self) -> None:
        self.manager.discover("pipe flow pressure loss internal diameter")
        extra = {"type": "function", "function": {"name": "update_plan", "parameters": {"type": "object"}}}
        observed = {}

        def reject(proposed_tools, result_content):
            observed["names"] = [tool["function"]["name"] for tool in proposed_tools]
            observed["payload"] = json.loads(result_content)
            raise ToolLoadAdmissionRejected("context budget exceeded")

        with self.assertRaises(ToolLoadAdmissionRejected):
            self.manager.load(
                [{"name": "calculate_pipe_hydraulics", "role": "required"}],
                admission_check=reject,
                extra_control_tools=[extra],
            )

        self.assertIn("calculate_pipe_hydraulics", observed["names"])
        self.assertIn("update_plan", observed["names"])
        self.assertEqual(observed["payload"]["status"], "loaded")
        self.assertEqual(self.manager.active_tool_names, ())

    def test_context_admission_success_commits_cumulative_tools(self) -> None:
        self.manager.discover("pipe flow pressure loss internal diameter")
        admitted = []

        def accept(proposed_tools, result_content):
            admitted.append((proposed_tools, json.loads(result_content)))

        result = self.manager.load(
            [{"name": "calculate_pipe_hydraulics", "role": "required"}],
            admission_check=accept,
        )
        self.assertEqual(result.active_names, ("calculate_pipe_hydraulics",))
        self.assertEqual(self.manager.active_tool_names, ("calculate_pipe_hydraulics",))
        self.assertEqual(admitted[0][1]["status"], "loaded")
        self.assertIn(
            "calculate_pipe_hydraulics",
            [tool["function"]["name"] for tool in admitted[0][0]],
        )

    def test_load_returns_full_schemas_and_activates_selected_tools(self) -> None:
        self.manager.discover("pipe flow pressure loss internal diameter")
        result = self.manager.load([{
            "name": "calculate_pipe_hydraulics",
            "role": "required",
            "reason": "Required to calculate flushing flow hydraulics.",
        }])
        self.assertEqual(result.newly_loaded, ("calculate_pipe_hydraulics",))
        self.assertEqual(result.active_names, ("calculate_pipe_hydraulics",))
        schema = result.tool_schemas[0]
        self.assertEqual(schema["function"]["name"], "calculate_pipe_hydraulics")
        self.assertIn("flow_rate_gpm", schema["function"]["parameters"]["properties"])
        self.assertNotIn("discover_tools", self.registry.list_names())

    def test_discovered_candidates_accumulate_across_searches(self) -> None:
        self.manager.discover("pipe flow pressure loss")
        self.manager.discover("electrical cable ampacity voltage drop")
        self.assertIn("calculate_pipe_hydraulics", self.manager.discovered_tool_names)
        self.assertIn("screen_cable_candidates", self.manager.discovered_tool_names)
        loaded = self.manager.load([{"name": "calculate_pipe_hydraulics", "role": "required"}])
        self.assertEqual(loaded.active_names, ("calculate_pipe_hydraulics",))

    def test_validate_execution_rejects_unloaded_tool(self) -> None:
        with self.assertRaises(ToolNotActive):
            self.manager.validate_execution("calculate_pipe_hydraulics")

    def test_active_tools_accumulate_across_searches_and_loads(self) -> None:
        self.manager.discover("pipe flow pressure loss")
        first = self.manager.load([{"name": "calculate_pipe_hydraulics", "role": "supporting"}])
        self.manager.discover("electrical cable ampacity voltage drop design current")
        second = self.manager.load([{"name": "screen_cable_candidates", "role": "required"}])
        self.assertEqual(first.active_names, ("calculate_pipe_hydraulics",))
        self.assertEqual(second.active_names, ("calculate_pipe_hydraulics", "screen_cable_candidates"))
        self.assertEqual(self.manager.active_tool_names, second.active_names)

    def test_already_active_tools_can_be_reselected_idempotently_and_promoted(self) -> None:
        self.manager.discover("pipe flow pressure loss")
        first = self.manager.load([{"name": "calculate_pipe_hydraulics", "role": "supporting"}])
        second = self.manager.load([{"name": "calculate_pipe_hydraulics", "role": "required", "reason": "Required."}])
        self.assertEqual(first.newly_loaded, ("calculate_pipe_hydraulics",))
        self.assertEqual(second.newly_loaded, ())
        self.assertEqual(self.manager.active_tools.get("calculate_pipe_hydraulics").role, "required")

    def test_active_schema_budget_rejects_load_atomically(self) -> None:
        manager = ToolDiscoveryManager(
            self.registry,
            ToolDiscoveryConfig(max_active_schema_chars=10),
        )
        manager.discover("pipe flow pressure loss")
        with self.assertRaises(ActiveToolBudgetExceeded):
            manager.load([{"name": "calculate_pipe_hydraulics", "role": "required"}])
        self.assertEqual(manager.active_tool_names, ())

    def test_load_rejects_duplicate_or_malformed_selections(self) -> None:
        self.manager.discover("pipe flow pressure loss")
        with self.assertRaises(InvalidToolSelection):
            self.manager.load([
                {"name": "calculate_pipe_hydraulics", "role": "required"},
                {"name": "calculate_pipe_hydraulics", "role": "required"},
            ])
        with self.assertRaises(InvalidToolSelection):
            self.manager.load([{"name": "calculate_pipe_hydraulics", "role": "unknown"}])
        with self.assertRaises(InvalidToolSelection):
            self.manager.load([{"name": "calculate_pipe_hydraulics", "role": "required", "extra": True}])

    def test_model_tools_include_controls_extra_controls_and_active_schemas(self) -> None:
        self.manager.discover("pipe flow pressure loss")
        self.manager.load([{"name": "calculate_pipe_hydraulics", "role": "required"}])
        extra = {"type": "function", "function": {"name": "update_plan", "parameters": {"type": "object"}}}
        tools = self.manager.model_tools(extra_control_tools=[extra])
        names = [tool["function"]["name"] for tool in tools]
        self.assertEqual(names, ["discover_tools", "load_tools", "update_plan", "calculate_pipe_hydraulics"])

    def test_handle_discover_control_returns_candidate_cards(self) -> None:
        response = self.manager.handle_control_call(
            DISCOVER_TOOLS_NAME,
            {"query": "pipe flow pressure loss"},
        )
        payload = json.loads(response.content)
        self.assertFalse(response.is_error)
        self.assertEqual(payload["status"], "ok")
        self.assertIsNone(response.updated_tools)

    def test_handle_load_control_returns_updated_model_tool_list(self) -> None:
        self.manager.discover("pipe flow pressure loss")
        response = self.manager.handle_control_call(
            LOAD_TOOLS_NAME,
            {"tools": [{"name": "calculate_pipe_hydraulics", "role": "required"}]},
        )
        payload = json.loads(response.content)
        self.assertFalse(response.is_error)
        self.assertEqual(payload["status"], "loaded")
        self.assertIsNotNone(response.updated_tools)
        names = [tool["function"]["name"] for tool in response.updated_tools or ()]
        self.assertIn("calculate_pipe_hydraulics", names)

    def test_control_errors_are_returned_without_mutating_active_set(self) -> None:
        response = self.manager.handle_control_call(
            LOAD_TOOLS_NAME,
            {"tools": [{"name": "not_discovered", "role": "required"}]},
        )
        self.assertTrue(response.is_error)
        self.assertIsNone(response.updated_tools)
        self.assertEqual(self.manager.active_tool_names, ())

    def test_mcp_tools_are_included_in_the_same_task_registry_index(self) -> None:
        mcp_registry = ToolRegistry()
        mcp_registry.register(ToolSpec(
            name="mcp_cooling_check_cycles",
            description="Check cooling water cycles of concentration and chemical treatment.",
            input_schema={
                "type": "object",
                "properties": {
                    "cycles": {"type": "number", "description": "Cycles of concentration."}
                },
            },
            source="mcp",
            metadata={
                "server": "cooling",
                "original_name": "check_cycles",
                "client": object(),
                "validator": object(),
            },
        ))
        manager = ToolDiscoveryManager(mcp_registry)
        batch = manager.discover("cooling water cycles concentration treatment")
        self.assertEqual(batch.candidates[0].name, "mcp_cooling_check_cycles")
        self.assertEqual(batch.candidates[0].module, "mcp.cooling")
        loaded = manager.load([{"name": "mcp_cooling_check_cycles", "role": "required"}])
        self.assertEqual(loaded.active_names, ("mcp_cooling_check_cycles",))
        self.assertEqual(loaded.tool_schemas[0]["function"]["name"], "mcp_cooling_check_cycles")

    def test_control_call_rejects_unknown_arguments(self) -> None:
        response = self.manager.handle_control_call(
            DISCOVER_TOOLS_NAME,
            {"query": "pipe flow", "unexpected": True},
        )
        self.assertTrue(response.is_error)
        self.assertIn("unsupported fields", json.loads(response.content)["error"])

    def test_refresh_removes_deleted_tools_from_active_set(self) -> None:
        self.manager.discover("pipe flow pressure loss")
        self.manager.load([{"name": "calculate_pipe_hydraulics", "role": "required"}])
        self.registry.unregister("calculate_pipe_hydraulics")
        refreshed = self.manager.refresh()
        self.assertEqual(refreshed.removed_active_names, ("calculate_pipe_hydraulics",))
        self.assertNotIn("calculate_pipe_hydraulics", self.manager.active_tool_names)
        self.assertEqual(refreshed.indexed_tool_count, 2)
        self.assertNotIn("calculate_pipe_hydraulics", self.manager.discovered_tool_names)

    def test_refresh_rebuilds_index_and_invalidates_old_candidate_pool(self) -> None:
        self.manager.discover("pipe flow pressure loss")
        self.registry.register(make_spec(
            "check_weir_capacity",
            "Check weir capacity and hydraulic flow over a spillway.",
            module="tools.engineering.drainage",
            properties={"design_flow": {"type": "number", "description": "Design flow rate."}},
        ))
        refreshed = self.manager.refresh()
        self.assertEqual(refreshed.indexed_tool_count, 4)
        self.assertEqual(self.manager.discovered_tool_names, ())
        with self.assertRaises(ToolNotDiscovered):
            self.manager.load([{"name": "calculate_pipe_hydraulics", "role": "required"}])
        new_batch = self.manager.discover("weir capacity spillway flow")
        self.assertIn("check_weir_capacity", [item.name for item in new_batch.candidates])

    def test_execution_guard_rejects_unloaded_tools(self) -> None:
        class FakeExecutor:
            def __init__(self, registry: ToolRegistry) -> None:
                self.registry = registry
                self.calls: list[str] = []

            async def execute(self, name: str, arguments: object) -> ToolResult:
                self.calls.append(name)
                return ToolResult(True, "executed")

        import asyncio

        executor = FakeExecutor(self.registry)
        rejected = asyncio.run(self.manager.execute_active(executor, "calculate_pipe_hydraulics", {}))
        self.assertFalse(rejected.ok)
        self.assertEqual(executor.calls, [])

        self.manager.discover("pipe flow pressure loss")
        self.manager.load([{"name": "calculate_pipe_hydraulics", "role": "required"}])
        accepted = asyncio.run(self.manager.execute_active(executor, "calculate_pipe_hydraulics", {}))
        self.assertTrue(accepted.ok)
        self.assertEqual(executor.calls, ["calculate_pipe_hydraulics"])

    def test_execute_active_rejects_executor_bound_to_another_registry(self) -> None:
        class FakeExecutor:
            def __init__(self) -> None:
                self.registry = ToolRegistry()

            async def execute(self, name: str, arguments: object) -> ToolResult:
                return ToolResult(True, "executed")

        import asyncio

        with self.assertRaises(ValueError):
            asyncio.run(self.manager.execute_active(FakeExecutor(), "tool", {}))


class LLMAdapterSubsetTests(unittest.TestCase):
    def test_subset_adapter_preserves_order_and_full_schema(self) -> None:
        registry = make_registry()
        selected = to_llm_tools_for_names(registry, ["screen_cable_candidates", "calculate_pipe_hydraulics"])
        self.assertEqual(
            [tool["function"]["name"] for tool in selected],
            ["screen_cable_candidates", "calculate_pipe_hydraulics"],
        )
        self.assertIn("design_current_a", selected[0]["function"]["parameters"]["properties"])

    def test_full_registry_adapter_remains_backward_compatible(self) -> None:
        registry = make_registry()
        self.assertEqual(len(to_llm_tools(registry)), len(registry.get_all()))

    def test_subset_adapter_rejects_duplicate_names(self) -> None:
        registry = make_registry()
        with self.assertRaises(ValueError):
            to_llm_tools_for_names(registry, ["calculate_pipe_hydraulics", "calculate_pipe_hydraulics"])


if __name__ == "__main__":
    unittest.main()
