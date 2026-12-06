import base64
import json
from pathlib import PurePosixPath
import shlex
from typing import Any
import unittest

import taskbridge
from pydantic import BaseModel, Field

from tool_system.catalog import render_catalog
from tool_system.decorator import tool
from tool_system.errors import ToolDefinitionError
from tool_system.executor import ToolExecutor
from tool_system.llm_adapter import to_llm_tools
from tool_system.loader import load_python_tools
from tool_system.mcp_adapter import mcp_name, register_mcp_tools
from tool_system.registry import ToolRegistry
from tool_system.schema import build_spec
from tool_system.types import ToolContext
from tools.bootstrap import TOOL_MODULES


class Nested(BaseModel):
    count: int = Field(ge=1, description="Positive count")


@tool(name="nested_example")
def nested(data: Nested, flag: bool = False) -> dict:
    """Test nested values.

    Args:
        data: Nested input object.
        flag: Example flag.

    Returns:
        Count and flag.
    """
    return {"count": data.count, "flag": flag}


@tool
def bad(value: str) -> str:
    """Missing parameter documentation.

    Returns:
        Value.
    """
    return value


@tool
def failing() -> str:
    """Raise an internal failure.

    Returns:
        Nothing.
    """
    raise RuntimeError("secret should not leak")


class FakeSession:
    def __init__(self, mcp: bool = False) -> None:
        self.mcp_servers = ([{"name": "apps", "url": "http://task/mcp/", "transport": "streamable-http"}]
                            if mcp else [])
        self.files = {"x.json": b'{"alpha": 1, "beta": 2}', "x.csv": b'a,b\n1,2\n3,4\n'}
        self.workdir = "/"
        self.instruction = ""
        self.final_message = ""
        self.logs: list[str] = []
        self.calls: list[tuple[str, dict[str, Any]]] = []

    def time_left(self) -> float | None:
        return None

    async def log(self, text: str, /) -> None:
        self.logs.append(text)

    async def exec(self, command: str, /) -> dict[str, Any]:
        if command == "cancel":
            raise taskbridge.Cancelled()
        arguments = shlex.split(command)
        if len(arguments) == 13 and arguments[7] == "ple-read":
            workdir = PurePosixPath(arguments[8])
            path, offset, size, limit = arguments[9:]
            relative = str(PurePosixPath(path).relative_to(workdir))
            data = self.files.get(path, self.files.get(relative))
            if data is None:
                return {"exit_code": 126, "output": "missing regular file"}
            content = data[int(offset):int(offset) + int(size)] if len(data) <= int(limit) else b""
            return {"exit_code": 0, "output": f"{len(data)}\t{len(data)}\t{path}\n" + base64.b64encode(content).decode()}
        if len(arguments) >= 9 and arguments[7] == "ple-probe":
            workdir = PurePosixPath(arguments[8])
            files = {str(PurePosixPath(workdir, path)): data for path, data in self.files.items()}
            rows = []
            for name in arguments[9:]:
                if name in files:
                    rows.append(f"file\t{len(files[name])}\t{name}")
                elif name == str(workdir) or any(path.startswith(name.rstrip("/") + "/") for path in files):
                    rows.append(f"directory\t-\t{name}")
                else:
                    rows.append(f"missing\t-\t{name}")
            return {"exit_code": 0, "output": "\n".join(rows)}
        return {"exit_code": 0, "output": command}

    async def read_file(self, path: str, /) -> bytes:
        if path not in self.files and PurePosixPath(path).is_absolute():
            path = str(PurePosixPath(path).relative_to(self.workdir))
        return self.files[path]

    async def write_file(self, path: str, content: bytes | str, /) -> int:
        self.files[path] = content.encode() if isinstance(content, str) else content
        return len(self.files[path])

    async def http(self, url: str, method: str, headers: dict[str, str], body: bytes, *, timeout_sec: int) -> taskbridge.HTTPReply:
        msg = json.loads(body)
        self.calls.append((url, msg))
        method = msg["method"]
        if method == "notifications/initialized":
            return {"status": 202, "headers": {}, "body": b""}
        if method == "initialize":
            result = {"protocolVersion": "2025-06-18", "capabilities": {"tools": {}}}
        elif method == "tools/list":
            if msg["params"].get("cursor"):
                result = {"tools": [{"name": "second", "description": "second", "inputSchema": {"type": "object"}}]}
            else:
                result = {"tools": [{"name": "echo", "description": "Echo input", "inputSchema": {
                    "type": "object", "properties": {"text": {"type": "string"}}, "required": ["text"]}}], "nextCursor": "next"}
        else:
            text = msg["params"].get("arguments", {}).get("text", "")
            result = {"content": [{"type": "text", "text": text}, {"type": "image", "data": "large_base64"}], "isError": text == "fail"}
        return {"status": 200, "headers": {}, "body": json.dumps({"jsonrpc": "2.0", "id": msg["id"], "result": result}).encode()}


class ToolTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self) -> None:
        self.registry = ToolRegistry()
        load_python_tools(self.registry, TOOL_MODULES)
        self.session = FakeSession()
        self.executor = ToolExecutor(self.registry, ToolContext(self.session))

    def test_registration_and_schema(self) -> None:
        names = self.registry.list_names()
        self.assertEqual(set(names), {"bash", "read_file", "write_file", "memory_read", "memory_write", "memory_update", "inspect_json", "preview_csv", "calculate_statistics", "read_pdf_pages", "search_pdf_text", "inspect_excel", "read_excel_range", "read_docx_blocks", "create_docx", "inspect_dxf", "query_dxf_entities", "calculate_pipe_hydraulics", "interpolate_curve", "check_schedule_resources", "validate_csv", "create_zip_archive", "check_site_layout", "route_planar_path", "check_planar_network", "create_ifc_site_model", "calculate_screened_sound", "inspect_image_region", "find_image_components", "match_image_symbols", "locate_plan_points", "write_csv_rows", "aggregate_csv", "calculate_assembly_bom", "route_rectilinear_3d", "check_rectilinear_network_3d", "write_ifc_extrusion_script", "rank_equipment_offsets", "check_mep_clearances", "read_spec_guide", "write_spec_docx", "write_xlsx_table", "query_ifc_entities", "calculate_room_photometry", "evaluate_feeder_options", "calculate_radial_faults", "check_generator_steps", "check_weir_capacity", "calculate_stage_storage", "check_hydrograph_storage", "calculate_open_channel", "summarize_reach_lengths", "reconcile_estimate_items", "calculate_revised_bond", "read_pdf_annotations", "read_pdf_text_positions", "read_xml_records", "trace_dependency_impact", "pack_indivisible_groups", "calculate_issue_cost", "check_fill_compaction", "check_fill_lift_coverage", "edit_docx_template", "derive_plume_time_controls", "assess_les_resolution", "project_solver_wallclock", "compare_foam_dictionaries", "analyze_threshold_crossings", "calculate_validation_error", "calculate_primary_settlement", "estimate_consolidation_time", "calculate_strain_settlement", "summarize_settlement_monitoring", "calculate_footing_bearing", "calculate_layered_footing_settlement", "check_wall_footing_stability", "calculate_footing_quantities", "check_footing_rc_section", "optimize_foundation_program", "schedule_resource_packages", "audit_resource_packages", "screen_shoring_options", "screen_scaffold_options", "screen_crane_positions", "build_weather_scenarios", "read_idf_objects", "calculate_life_cycle_cost", "simulate_heat_rejection", "describe_heat_rejection_model", "check_cooling_water_cycles", "read_eml_message", "check_frontage_canopy", "compare_landscape_water_demand", "compare_les_ambient_basis", "calculate_duct_mutual_heating", "calculate_cable_heat_balance", "screen_cable_candidates", "optimize_cable_program", "write_dxf_schedule", "calculate_cable_pull", "calculate_trench_takeoff", "lookup_discrete_xlsx", "calculate_construction_rollup", "write_xlsx_formulas", "search_xlsx_cells", "check_pv_string_design", "audit_test_matrix", "reconcile_feeder_capacity", "map_roof_load_cells", "screen_roof_deck_options", "analyze_shear_diaphragm", "audit_roof_deck_zones", "condense_precast_wall_segments", "analyze_membrane_diaphragm", "register_ply_survey", "calculate_flexible_diaphragm_beam", "check_confined_base_heave", "integrate_layered_wall_pressure", "check_anchored_wall_toe", "check_tieback_bond_geometry", "audit_interval_load_window", "audit_catalog_membership", "calculate_wind_patch_transfer", "check_independent_wall_panels", "solve_structured_diaphragm", "read_ifc_property_sets"})
        self.assertEqual(len(to_llm_tools(self.registry)), 126)
        spec = self.registry.get("preview_csv")
        self.assertEqual(spec.input_schema["required"], ["path"])
        self.assertNotIn("context", spec.input_schema["properties"])
        self.assertEqual(spec.input_schema["properties"]["max_rows"]["default"], 10)
        self.assertEqual(spec.input_schema["properties"]["max_rows"]["maximum"], 100)
        self.assertIn("Maximum", spec.input_schema["properties"]["max_rows"]["description"])
        with self.assertRaises(ToolDefinitionError):
            load_python_tools(self.registry, TOOL_MODULES)
        with self.assertRaises(ToolDefinitionError):
            build_spec(bad)
        self.assertIn("calculate_statistics", render_catalog())

    async def test_builtin_and_data(self):
        async def call(name, args):
            result = await self.executor.execute(name, args)
            self.assertTrue(result.ok, result.content)
            return result.content
        self.assertEqual(await call("bash", {"command": "echo hi"}), "exit code 0\necho hi")
        self.assertIn("alpha", await call("read_file", {"path": "x.json"}))
        self.assertEqual(await call("write_file", {"path": "new", "content": "é"}), "wrote 2 bytes to new")
        self.assertEqual(json.loads(await call("inspect_json", {"path": "x.json", "max_items": 1}))["keys"], ["alpha"])
        self.assertTrue(json.loads(await call("preview_csv", {"path": "x.csv", "max_rows": 1}))["has_more"])
        self.assertEqual(json.loads(await call("calculate_statistics", {"values": [1, 2, 3]}))["mean"], 2)

    async def test_bash_failure_and_timeout_status(self):
        async def exec_result(command):
            if command == "failure":
                return {"exit_code": 2, "output": "diagnostic"}
            return {"exit_code": 0, "output": "partial", "timed_out": True, "truncated": True}

        self.session.exec = exec_result
        failed = await self.executor.execute("bash", {"command": "failure"})
        timed_out = await self.executor.execute("bash", {"command": "timeout"})
        self.assertFalse(failed.ok)
        self.assertIn("exit code 2\ndiagnostic", failed.content)
        self.assertFalse(timed_out.ok)
        self.assertTrue(timed_out.truncated)
        self.assertEqual(timed_out.status, "outcome_unknown")

    async def test_validation_and_nested(self) -> None:
        self.registry.register(build_spec(nested))
        self.registry.register(build_spec(failing))
        result = await self.executor.execute("nested_example", {"data": {"count": 2}})
        self.assertEqual(json.loads(result.content), {"count": 2, "flag": False})
        for name, args in [("missing", {}), ("preview_csv", {"path": "x.csv", "max_rows": 0}),
                           ("read_file", {"path": "x.json", "context": {}}),
                           ("nested_example", {"data": {"count": 0}}), ("failing", {})]:
            result = await self.executor.execute(name, args)
            self.assertFalse(result.ok)
            self.assertNotIn("secret", result.content)
        with self.assertRaises(taskbridge.Cancelled):
            await self.executor.execute("bash", {"command": "cancel"})

    async def test_mcp_real_client_mock_transport(self) -> None:
        session = FakeSession(mcp=True)
        await register_mcp_tools(self.registry, session)
        self.assertIn("mcp_apps_echo", self.registry.list_names())
        self.assertIn("mcp_apps_second", self.registry.list_names())
        executor = ToolExecutor(self.registry, ToolContext(session))
        result = await executor.execute("mcp_apps_echo", {"text": "hi"})
        self.assertTrue(result.ok)
        self.assertIn("hi", result.content)
        self.assertNotIn("large_base64", result.content)
        self.assertEqual(session.calls[-1][1]["params"]["name"], "echo")
        calls = len(session.calls)
        self.assertFalse((await executor.execute("mcp_apps_echo", {})).ok)
        self.assertEqual(len(session.calls), calls)
        self.assertFalse((await executor.execute("mcp_apps_echo", {"text": "fail"})).ok)
        self.assertLessEqual(len(mcp_name("apps", "x" * 100)), 64)
        self.assertNotEqual(mcp_name("apps", "a.b"), mcp_name("apps", "a_b"))
        fresh = ToolRegistry()
        load_python_tools(fresh, TOOL_MODULES)
        await register_mcp_tools(fresh, FakeSession())
        self.assertNotIn("mcp_apps_echo", fresh.list_names())

    async def test_mcp_unavailable(self) -> None:
        session = FakeSession(mcp=True)
        async def failed(*a, **kw):
            raise taskbridge.TaskError("server unavailable")
        session.http = failed
        await register_mcp_tools(self.registry, session)
        self.assertEqual(len(self.registry.list_names()), 126)
        self.assertIn("unavailable", session.logs[0])


if __name__ == "__main__":
    unittest.main()
