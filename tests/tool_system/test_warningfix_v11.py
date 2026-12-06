"""Regression tests for the second, targeted type-boundary maintenance pass."""
import base64
import json
import sys
import unittest
from typing import Any
from unittest.mock import AsyncMock, Mock

from websockets.asyncio.server import ServerConnection

import taskbridge
from test_system import FakeSession
from tool_system.executor import ToolExecutor
from tool_system.mcp_adapter import format_mcp_result, mcp_spec, register_mcp_tools
from tool_system.registry import ToolRegistry
from tool_system.types import ToolContext
from tools.cad_bim.ifc_properties import _scalar
from tools.engineering.les_ambient import AmbientState, _properties
from tools.engineering.cable_thermal import CableHeatCase, _heat


class Transport:
    """Return controlled HTTP/JSON-RPC replies without contacting a server."""
    def __init__(self, result: object = None, status: int = 200) -> None:
        self.result = result
        self.status = status

    async def http(self, url: str, method: str, headers: dict[str, str], body: bytes,
                   *, timeout_sec: int) -> taskbridge.HTTPReply:
        request = json.loads(body)
        return {"status": self.status, "headers": {}, "body": json.dumps({
            "jsonrpc": "2.0", "id": request.get("id"), "result": self.result,
        }).encode()}


class WarningFixV11Tests(unittest.IsolatedAsyncioTestCase):
    async def test_http_failure_on_notification_is_not_success(self) -> None:
        client = taskbridge.MCPClient(Transport(status=403), "http://mock/mcp")
        with self.assertRaisesRegex(taskbridge.MCPError, "HTTP 403"):
            await client.rpc("notifications/initialized", notify=True)
        self.assertIsNone(await taskbridge.MCPClient(Transport(status=202), "http://mock/mcp").rpc(
            "notifications/initialized", notify=True))

    async def test_non_object_rpc_result_is_rejected(self) -> None:
        for bad in (None, [], "wrong", 1):
            with self.subTest(bad=bad):
                client = taskbridge.MCPClient(Transport(bad), "http://mock/mcp")
                with self.assertRaisesRegex(taskbridge.MCPError, "object result"):
                    await client.call_tool("x", {})
        self.assertEqual(await taskbridge.MCPClient(Transport({}), "http://mock/mcp").call_tool("x", {}), {})

    async def test_invalid_tool_list_and_cursor_are_rejected(self) -> None:
        for bad in ({}, {"tools": None}, {"tools": [], "nextCursor": 12}):
            with self.subTest(bad=bad):
                client = taskbridge.MCPClient(Transport(bad), "http://mock/mcp")
                with self.assertRaises(taskbridge.MCPError):
                    await client.list_tools()
        self.assertEqual(await taskbridge.MCPClient(Transport({"tools": []}), "http://mock/mcp").list_tools(), [])

    async def test_tools_list_rejects_invalid_page_limit(self) -> None:
        client = taskbridge.MCPClient(Transport({"tools": []}), "http://mock/mcp")
        for limit in (0, -1, True, 1.5):
            with self.subTest(limit=limit):
                with self.assertRaises(ValueError):
                    await client.list_tools(max_pages=limit)

    async def test_tools_list_rejects_incomplete_pagination(self) -> None:
        client = taskbridge.MCPClient(Transport({"tools": [], "nextCursor": "next"}), "http://mock/mcp")
        with self.assertRaisesRegex(taskbridge.MCPError, "pagination incomplete"):
            await client.list_tools(max_pages=1)

    async def test_tools_list_rejects_repeated_cursor(self) -> None:
        client = taskbridge.MCPClient(Transport({"tools": [], "nextCursor": "same"}), "http://mock/mcp")
        with self.assertRaisesRegex(taskbridge.MCPError, "repeated nextCursor"):
            await client.list_tools(max_pages=3)

    async def test_empty_cursor_is_round_tripped_and_null_is_invalid(self) -> None:
        requests = []

        class Pages(Transport):
            async def http(self, url, method, headers, body, *, timeout_sec):
                request = json.loads(body)
                requests.append(request["params"])
                result = {"tools": [], "nextCursor": ""} if len(requests) == 1 else {"tools": []}
                return await Transport(result).http(url, method, headers, body, timeout_sec=timeout_sec)

        self.assertEqual(await taskbridge.MCPClient(Pages(), "http://mock/mcp").list_tools(), [])
        self.assertEqual(requests, [{}, {"cursor": ""}])
        with self.assertRaisesRegex(taskbridge.MCPError, "invalid nextCursor"):
            await taskbridge.MCPClient(Transport({"tools": [], "nextCursor": None}), "http://mock/mcp").list_tools()

    async def test_registration_report_distinguishes_failed_and_partial_servers(self) -> None:
        class MixedServers(FakeSession):
            async def http(self, url, method, headers, body, *, timeout_sec):
                request = json.loads(body)
                if request["method"] == "tools/list":
                    valid = {"name": "read_result", "inputSchema": {"type": "object"}}
                    if url.endswith("/cycle"):
                        result = {"tools": [valid], "nextCursor": "repeated"}
                    elif url.endswith("/partial"):
                        result = {"tools": [valid, {"name": "bad", "inputSchema": []}, valid]}
                    else:
                        result = {"tools": [valid]}
                    return await Transport(result).http(url, method, headers, body, timeout_sec=timeout_sec)
                return await super().http(url, method, headers, body, timeout_sec=timeout_sec)

        session = MixedServers()
        session.mcp_servers = [{"name": name, "url": "http://mock/" + name} for name in ("good", "partial", "cycle")]
        registry = ToolRegistry()
        report = await register_mcp_tools(registry, session)
        statuses = {entry.service: entry for entry in report}
        self.assertEqual(set(registry.list_names()), {"mcp_good_read_result", "mcp_partial_read_result"})
        self.assertEqual(statuses["good"].status, "ready")
        self.assertEqual((statuses["partial"].status, statuses["partial"].registered, statuses["partial"].skipped),
                         ("partial", 1, 2))
        self.assertEqual((statuses["cycle"].status, statuses["cycle"].stage), ("incomplete", "pagination"))

    async def test_session_http_types(self) -> None:
        url = "http://mock/mcp"
        session = taskbridge.Session(Mock(spec=ServerConnection), {"instruction": "test", "mcp_servers": [{"url": url}]})
        raw: dict[str, Any] = {"ok": True, "status": 200, "headers": {"X-Test": "ok"},
                               "body_b64": base64.b64encode(b"hello").decode()}
        session.request = AsyncMock(return_value=raw)
        self.assertEqual(await session.http(url), {"status": 200, "headers": {"X-Test": "ok"}, "body": b"hello", "truncated": False})
        for update in ({"status": True}, {"status": "200"}, {"status": 99}, {"headers": []}, {"headers": {"x": 1}}):
            with self.subTest(update=update):
                session.request = AsyncMock(return_value={**raw, **update})
                with self.assertRaises(taskbridge.TaskError):
                    await session.http(url)

    async def test_executor_rejects_malformed_mcp_envelope(self) -> None:
        for bad in ({"isError": "false", "content": []}, {"content": None}):
            registry = ToolRegistry()
            registry.register(mcp_spec("mock", taskbridge.MCPClient(Transport(bad), "http://mock/mcp"),
                                      {"name": "x", "inputSchema": {"type": "object"}}))
            result = await ToolExecutor(registry, ToolContext(FakeSession())).execute("mcp_mock_x", {})
            self.assertFalse(result.ok)
            self.assertIn("ValueError", result.content)
        self.assertEqual(format_mcp_result({"content": [{"type": "text", "text": "hi"}]}), "hi")

    async def test_failed_mcp_initialization_does_not_register_tools(self) -> None:
        class FailingNotification(FakeSession):
            async def http(self, url: str, method: str, headers: dict[str, str], body: bytes, *, timeout_sec: int) -> taskbridge.HTTPReply:
                if json.loads(body)["method"] == "notifications/initialized":
                    return {"status": 500, "headers": {}, "body": b"failure"}
                return await super().http(url, method, headers, body, timeout_sec=timeout_sec)
        session = FailingNotification(mcp=True)
        registry = ToolRegistry()
        await register_mcp_tools(registry, session)
        self.assertEqual(registry.list_names(), [])
        self.assertIn("unavailable", session.logs[0])

    async def test_subprocess_optional_streams(self) -> None:
        session = taskbridge.Session(Mock(spec=ServerConnection), {"instruction": "test"})
        session.log = AsyncMock()
        output: list[bytes] = []
        async def on_line(line: bytes) -> None:
            output.append(line)
        result = await taskbridge.run_process([sys.executable, "-c", "import sys; print(sys.stdin.read()); print('err', file=sys.stderr)"],
                                              session, stdin=b"hello", on_line=on_line)
        self.assertEqual(result.code, 0)
        self.assertEqual(output, [b"hello"])
        self.assertIn("err", result.stderr)
        result = await taskbridge.run_process([sys.executable, "-c", "print('ignored')"], session)
        self.assertEqual(result.code, 0)

    def test_typed_engineering_records(self) -> None:
        self.assertEqual(_scalar("IFCBOOLEAN(.T.)"), {"ifc_type": "IFCBOOLEAN", "value": True, "raw": "IFCBOOLEAN(.T.)"})
        self.assertEqual(_scalar("IFCREAL(3.25)")["value"], 3.25)
        self.assertEqual(_scalar("IFCLABEL('A''B')")["value"], "A'B")
        state = AmbientState(state_id="x", temperature_k=300, specific_heat_j_kg_k=1005, pressure_pa=100000)
        density, basis = _properties(state)
        self.assertAlmostEqual(density, 100000 / (287.05 * 300))
        self.assertEqual(basis, "ideal_gas_dry_air")
        with self.assertRaises(ValueError):
            _properties(state.model_copy(update={"pressure_pa": None}))
        c = CableHeatCase(id="c", installation="raceway", ambient_c=30, conductor_temp_c=90,
                          terminal_ampacity_a=80, ccc=3, resistance_75_ohm_per_kft=0.2,
                          resistance_temp_coefficient=0.004, raceway_reference_ampacity_a=100)
        out = _heat(c)
        self.assertEqual(out["corrected_ampacity_a"], 80)
        self.assertTrue(out["termination_limited"])
        self.assertNotIn("ri", out)
