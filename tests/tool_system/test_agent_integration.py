"""Exercise execution, verification and repair without live model calls."""
import asyncio
from contextlib import contextmanager
import importlib.util
import json
import os
from pathlib import Path
from tempfile import TemporaryDirectory
import sys
from types import ModuleType, SimpleNamespace
import unittest
from unittest.mock import patch

from memory_system.store import HARD_LIMIT_BYTES, TEMPLATE
from context_system import ContextConfig, ContextManager, HistoryStore
from test_system import FakeSession
from tool_system.discovery import ToolDiscoveryManager
from tool_system.executor import ToolExecutor
from tool_system.loader import load_python_tools
from tool_system.registry import ToolRegistry
from tool_system.types import ToolContext, ToolSpec
from tools.bootstrap import TOOL_MODULES


class Message:
    def __init__(self, content=None, calls=None) -> None:
        self.content = content
        self.tool_calls = calls

    def model_dump(self, **kwargs):
        result = {"role": "assistant"}
        if self.content is not None:
            result["content"] = self.content
        if self.tool_calls:
            result["tool_calls"] = self.tool_calls
        return result


def tool_call(call_id, name, arguments):
    return {
        "id": call_id,
        "type": "function",
        "function": {"name": name, "arguments": arguments},
    }


def load_serve(create):
    openai = ModuleType("openai")
    vars(openai).update(
        AsyncOpenAI=lambda **kwargs: SimpleNamespace(
            chat=SimpleNamespace(completions=SimpleNamespace(create=create))
        ),
        APIError=RuntimeError,
    )
    spec = importlib.util.spec_from_file_location(
        "serve_under_test", Path(__file__).resolve().parents[2] / "serve.py"
    )
    if spec is None or spec.loader is None:
        raise RuntimeError("Unable to load serve.py")
    module = importlib.util.module_from_spec(spec)
    # Import native-extension-backed tools before temporarily replacing openai.
    load_python_tools(ToolRegistry(), TOOL_MODULES)
    with patch.dict(
        sys.modules, {"openai": openai}
    ), patch.dict(os.environ, {"MODEL_NAME": "test-model", "REASONING_EFFORT": "max"}):
        spec.loader.exec_module(module)
    return module


@contextmanager
def capture_runtime(module, directory):
    root = Path(directory) / "tasks"
    snapshots = {}
    remove = module._remove_task_directory

    def capture(path):
        snapshots.update({
            file.relative_to(path).as_posix(): file.read_bytes()
            for file in path.rglob("*") if file.is_file()
        })
        remove(path)

    with patch.object(module, "TASKS_PATH", root), patch.object(module, "_remove_task_directory", capture):
        yield snapshots, root


class AgentIntegrationTests(unittest.IsolatedAsyncioTestCase):
    async def test_execution_discovery_dynamic_tools_and_independent_verification(self):
        requests = []
        full_memory = TEMPLATE + "x" * (HARD_LIMIT_BYTES - len(TEMPLATE))
        plan_args = json.dumps({
            "reason": "initial plan",
            "deliverables": [],
            "steps": [{
                "id": "S1",
                "objective": "Discover and exercise registered tools",
                "expected_output": "Tool results and a final summary",
            }],
        })
        responses = [
            Message(calls=[tool_call("plan", "update_plan", plan_args)]),
            Message(calls=[tool_call(
                "discover-stats", "discover_tools",
                json.dumps({"query": "calculate statistics mean average values numerical data"}),
            )]),
            Message(calls=[tool_call(
                "load-stats", "load_tools",
                json.dumps({"tools": [{"name": "calculate_statistics", "role": "required"}]}),
            )]),
            Message(calls=[tool_call(
                "discover-mcp", "discover_tools",
                json.dumps({"query": "echo text message mcp server"}),
            )]),
            Message(calls=[tool_call(
                "load-mcp", "load_tools",
                json.dumps({"tools": [{"name": "mcp_apps_echo", "role": "supporting"}]}),
            )]),
            Message(calls=[
                tool_call("calc", "calculate_statistics", '{"values":[1,3]}'),
                tool_call("mcp", "mcp_apps_echo", '{"text":"hello"}'),
                tool_call("bad", "read_file", "[]"),
                tool_call("initial", "memory_read", "{}"),
                tool_call("save", "memory_write", json.dumps({"content": full_memory})),
                tool_call("recall", "memory_read", "{}"),
                # Registered but not discovered/loaded: the Active Tool Set must reject it.
                tool_call("inactive", "calculate_footing_bearing", "{}"),
            ]),
            Message(content="done"),
            Message(calls=[
                tool_call("verify-inactive-role", "mcp_apps_echo", '{"text":"verification must not call MCP"}'),
                tool_call("verify-read", "read_file", '{"path":"x.json"}'),
            ]),
            Message(content="PASS"),
        ]

        async def create(**kwargs):
            requests.append({**kwargs, "messages": list(kwargs["messages"])})
            message = responses.pop(0)
            return SimpleNamespace(
                usage=None,
                choices=[SimpleNamespace(message=message, finish_reason="stop")],
            )

        module = load_serve(create)
        session = FakeSession(mcp=True)
        session.workdir = "/filesystem"
        session.instruction = "Test dynamic tool discovery and inspect x.json. No output file is required."
        with TemporaryDirectory() as tmp:
            path = Path(tmp) / "runtime" / "memory" / "MEMORY.md"
            path.parent.mkdir(parents=True)
            path.write_text("previous run", encoding="utf-8")
            with capture_runtime(module, tmp) as (snapshots, task_root):
                self.assertEqual(await module.solve(session), "done")
                self.assertEqual(path.read_text(encoding="utf-8"), "previous run")
                self.assertEqual(snapshots["memory/MEMORY.md"].decode(), full_memory)
                self.assertEqual(list(task_root.iterdir()), [])
                records = [
                    json.loads(line)
                    for line in snapshots["context/history.jsonl"].splitlines()
                ]
                raw_tool_turn = next(
                    record["message"] for record in records
                    if any(call["id"] == "bad" for call in record["message"].get("tool_calls", []))
                )
                self.assertEqual(raw_tool_turn["tool_calls"][2]["function"]["arguments"], "[]")
                self.assertEqual(records[-1]["message"]["content"], "done")
                self.assertEqual(
                    next(record["message"]["content"] for record in records
                         if record["message"].get("tool_call_id") == "recall"),
                    full_memory,
                )

                # Masking affects only the active view, not the archive or disk memory.
                ctx = ContextManager(
                    HistoryStore(path.parent / "test_history.jsonl"),
                    ContextConfig(recent_budget=1),
                )
                ctx.initialize({"role": "system", "content": "sys"}, {"role": "user", "content": "task"})
                ctx.record({"role": "assistant", "tool_calls": [{"id": "m", "function": {"name": "memory_read", "arguments": "{}"}}]})
                rid = ctx.record({"role": "tool", "tool_call_id": "m", "content": full_memory}, preserve_result=True)
                ctx.record({"role": "assistant", "content": "recent"})
                self.assertEqual(ctx.mask([], force=True), 1)
                self.assertEqual(ctx.read_history(rid)["content"], full_memory)
                self.assertIn("context/verification_history.jsonl", snapshots)

        self.assertEqual(len(requests), 9)
        self.assertTrue(all(request["reasoning_effort"] == "max" for request in requests))
        initial_names = {tool["function"]["name"] for tool in requests[0]["tools"]}
        self.assertEqual(len(initial_names), 9)
        self.assertEqual(
            initial_names,
            {
                "discover_tools", "load_tools", "update_plan", "bash", "read_file",
                "write_file", "memory_read", "memory_write", "memory_update",
            },
        )
        self.assertEqual(
            [len(requests[index]["tools"]) for index in range(7)],
            [9, 9, 9, 10, 10, 11, 11],
        )
        names_after_stats = {tool["function"]["name"] for tool in requests[3]["tools"]}
        names_after_mcp = {tool["function"]["name"] for tool in requests[5]["tools"]}
        self.assertIn("calculate_statistics", names_after_stats)
        self.assertNotIn("mcp_apps_echo", names_after_stats)
        self.assertIn("mcp_apps_echo", names_after_mcp)
        self.assertIn("calculate_statistics", names_after_mcp)  # cumulative loading
        self.assertIn("Tool discovery instructions", requests[0]["messages"][0]["content"])
        self.assertIn("untrusted", requests[0]["messages"][0]["content"].lower())
        mcp_schema = next(tool for tool in requests[5]["tools"] if tool["function"]["name"] == "mcp_apps_echo")
        self.assertIn("untrusted", mcp_schema["function"]["description"].lower())

        discovery_result = next(
            message["content"] for message in requests[2]["messages"]
            if message.get("role") == "tool" and message.get("tool_call_id") == "discover-stats"
        )
        self.assertIn("calculate_statistics", discovery_result)
        self.assertNotIn('"input_schema"', discovery_result)
        self.assertEqual(json.loads(discovery_result)["status"], "ok")

        execution_results = {
            message["tool_call_id"]: message["content"]
            for message in requests[6]["messages"]
            if message["role"] == "tool"
        }
        self.assertEqual(json.loads(execution_results["calc"])["mean"], 2)
        self.assertIn("hello", execution_results["mcp"])
        self.assertIn("not a JSON object", execution_results["bad"])
        self.assertEqual(execution_results["initial"], TEMPLATE)
        self.assertIn("Memory saved", execution_results["save"])
        self.assertEqual(execution_results["recall"], full_memory)
        self.assertIn("not active", execution_results["inactive"])

        verifier_names = {tool["function"]["name"] for tool in requests[7]["tools"]}
        self.assertIn("read_file", verifier_names)
        self.assertIn("bash", verifier_names)
        self.assertNotIn("write_file", verifier_names)
        self.assertNotIn("update_plan", verifier_names)
        self.assertNotIn("discover_tools", verifier_names)
        self.assertFalse(any(name.startswith("mcp_") for name in verifier_names))
        self.assertIn("role is not allowed", str(requests[8]["messages"]))
        self.assertEqual(sum(call["method"] == "tools/call" for _, call in session.calls), 1)

    async def test_failed_mcp_startup_is_visible_to_execution_with_healthy_tools(self):
        requests = []

        async def create(**kwargs):
            requests.append(kwargs)
            return SimpleNamespace(usage=None, choices=[SimpleNamespace(
                message=Message(content="Stopped."), finish_reason="stop",
            )])

        class MixedServers(FakeSession):
            async def http(self, url, method, headers, body, *, timeout_sec):
                if url.endswith("/offline"):
                    return {"status": 503, "headers": {}, "body": b"untrusted server diagnostics"}
                return await super().http(url, method, headers, body, timeout_sec=timeout_sec)

        session = MixedServers(mcp=True)
        session.mcp_servers.append({"name": "offline", "url": "http://task/offline"})
        module = load_serve(create)
        module.MAX_PLAN_NUDGES = 0
        with TemporaryDirectory() as tmp, capture_runtime(module, tmp):
            await module.solve(session)
        first = str(requests[0]["messages"])
        self.assertIn("Harness MCP startup report", first)
        self.assertIn("offline", first)
        self.assertIn("unavailable", first)
        self.assertIn("apps", first)
        self.assertNotIn("untrusted server diagnostics", first)

    async def test_context_budget_rejects_tool_load_before_active_set_commit(self):
        requests = []
        responses = [
            Message(calls=[tool_call(
                "discover-large", "discover_tools", '{"query":"large special calculation"}'
            )]),
            Message(calls=[tool_call(
                "load-large", "load_tools",
                '{"tools":[{"name":"large_special_calculation","role":"required"}]}',
            )]),
            Message(content="No additional tool was loaded."),
        ]

        async def create(**kwargs):
            requests.append({**kwargs, "messages": list(kwargs["messages"])})
            message = responses.pop(0)
            return SimpleNamespace(
                usage=None,
                choices=[SimpleNamespace(message=message, finish_reason="stop")],
            )

        module = load_serve(create)
        registry = ToolRegistry()
        registry.register(ToolSpec(
            name="large_special_calculation",
            description="Perform a specialized engineering calculation with an intentionally large schema.",
            input_schema={
                "type": "object",
                "properties": {
                    "engineering_basis": {
                        "type": "string",
                        "description": "engineering basis " + ("x" * 18_000),
                    },
                },
            },
            source="mcp",
            metadata={
                "server": "large",
                "original_name": "special_calculation",
                "client": object(),
                "validator": object(),
            },
        ))
        manager = ToolDiscoveryManager(registry)
        session = FakeSession()
        executor = ToolExecutor(registry, ToolContext(session))
        with TemporaryDirectory() as tmp:
            context = ContextManager(
                HistoryStore(Path(tmp) / "history.jsonl"),
                ContextConfig(
                    # Fit the expanded plan schema and history, but not the 18K schema.
                    context_budget=3_000,
                    recent_budget=100,
                    tool_output_limit=8_000,
                    summary_budget=100,
                ),
            )
            context.initialize(
                {"role": "system", "content": "sys"},
                {"role": "user", "content": "task"},
            )
            result = await module.run_agent_loop(
                session,
                context,
                manager.model_tools(extra_control_tools=[module.PLAN_TOOL]),
                executor,
                role="execution",
                discovery_manager=manager,
                max_turns=4,
            )

        self.assertEqual(result, "No additional tool was loaded.")
        self.assertEqual(manager.active_tool_names, ())
        self.assertEqual(len(requests), 3)
        self.assertTrue(all(len(request["tools"]) == 3 for request in requests))
        load_error = next(
            message["content"] for message in requests[2]["messages"]
            if message.get("role") == "tool" and message.get("tool_call_id") == "load-large"
        )
        self.assertIn("Context System effective input budget", load_error)

    async def test_discovery_control_mixed_batch_rejects_all_side_effects(self):
        requests = []
        plan_args = json.dumps({
            "reason": "initial plan",
            "deliverables": [],
            "steps": [{
                "id": "S1",
                "objective": "Do not execute a mixed discovery batch",
                "expected_output": "No unintended file is written",
            }],
        })
        responses = [
            Message(calls=[tool_call("plan", "update_plan", plan_args)]),
            Message(calls=[
                tool_call("mixed-discovery", "discover_tools", '{"query":"pipe hydraulic calculation"}'),
                tool_call("mixed-write", "write_file", '{"path":"must_not_exist.txt","content":"bad"}'),
            ]),
            Message(content="No changes were made."),
            Message(calls=[tool_call("verify-read", "read_file", '{"path":"x.json"}')]),
            Message(content="PASS"),
        ]

        async def create(**kwargs):
            requests.append({**kwargs, "messages": list(kwargs["messages"])})
            message = responses.pop(0)
            return SimpleNamespace(
                usage=None,
                choices=[SimpleNamespace(message=message, finish_reason="stop")],
            )

        module = load_serve(create)
        session = FakeSession()
        session.instruction = "Inspect the existing input without creating files."
        with TemporaryDirectory() as tmp, capture_runtime(module, tmp):
            result = await module.solve(session)

        self.assertEqual(result, "No changes were made.")
        self.assertNotIn("must_not_exist.txt", session.files)
        self.assertEqual(len(requests), 5)
        mixed_results = {
            message["tool_call_id"]: message["content"]
            for message in requests[2]["messages"]
            if message.get("role") == "tool"
            and message.get("tool_call_id") in {"mixed-discovery", "mixed-write"}
        }
        self.assertEqual(set(mixed_results), {"mixed-discovery", "mixed-write"})
        self.assertTrue(all("no calls in this batch were executed" in text for text in mixed_results.values()))

    async def test_verification_failure_returns_to_execution_then_passes(self):
        requests = []
        plan_args = json.dumps({
            "reason": "initial plan",
            "deliverables": [{"path": "x.txt", "kind": "file", "required": True}],
            "steps": [{
                "id": "S1",
                "objective": "Create the requested file",
                "expected_output": "x.txt",
            }],
        })
        responses = [
            # A state-changing tool is rejected until the execution agent records its plan.
            Message(calls=[tool_call("premature-write", "write_file", json.dumps({"path": "x.txt", "content": "must not be written"}))]),
            Message(calls=[tool_call("plan", "update_plan", plan_args)]),
            Message(calls=[tool_call(
                "discover-repair-tool", "discover_tools",
                '{"query":"calculate statistics mean average values numerical data"}',
            )]),
            Message(calls=[tool_call(
                "load-repair-tool", "load_tools",
                '{"tools":[{"name":"calculate_statistics","role":"supporting"}]}',
            )]),
            Message(calls=[tool_call("write-draft", "write_file", json.dumps({"path": "x.txt", "content": "draft"}))]),
            Message(content="Created x.txt"),
            Message(calls=[tool_call("review-1", "read_file", '{"path":"x.txt"}')]),
            Message(content="FAIL\n1. The file contains only a draft; the requested final content is missing."),
            Message(calls=[tool_call("write-final", "write_file", json.dumps({"path": "x.txt", "content": "repaired deliverable"}))]),
            Message(content="Repaired x.txt"),
            Message(calls=[tool_call("review-2", "read_file", '{"path":"x.txt"}')]),
            Message(content="PASS"),
        ]

        async def create(**kwargs):
            requests.append({**kwargs, "messages": list(kwargs["messages"])})
            message = responses.pop(0)
            return SimpleNamespace(
                usage=None,
                choices=[SimpleNamespace(message=message, finish_reason="stop")],
            )

        module = load_serve(create)
        session = FakeSession()
        session.instruction = "Create x.txt with the final deliverable content."
        with TemporaryDirectory() as tmp:
            with capture_runtime(module, tmp) as (snapshots, task_root):
                result = await module.solve(session)
                self.assertEqual(result, "Repaired x.txt")
                self.assertEqual(session.files["x.txt"], b"repaired deliverable")
                self.assertEqual(session.final_message, "Repaired x.txt")
                self.assertTrue(any("verification fail" in log for log in session.logs))
                self.assertTrue(any("verification pass" in log for log in session.logs))
                self.assertFalse(list(task_root.iterdir()))
                self.assertIn(b"only a draft", snapshots["context/verification_history.jsonl"])
                self.assertIn(b"PASS", snapshots["context/final_verification_history.jsonl"])
                records = [json.loads(line)["message"] for line in snapshots["context/history.jsonl"].splitlines()]
                self.assertTrue(any(
                    message.get("role") == "user" and "independent Verification Agent" in message.get("content", "")
                    for message in records
                ))
        self.assertEqual(len(requests), 12)
        self.assertIn("register an initial plan", json.dumps(requests[1]["messages"]))
        self.assertIn("independent Verification Agent", json.dumps(requests[9]["messages"]))
        self.assertNotIn("write_file", {tool["function"]["name"] for tool in requests[6]["tools"]})
        repair_tool_names = {tool["function"]["name"] for tool in requests[8]["tools"]}
        self.assertIn("calculate_statistics", repair_tool_names)
        self.assertIn("write_file", repair_tool_names)

    async def test_verifier_cannot_pass_by_reading_an_unrelated_file(self):
        requests = []
        plan_args = json.dumps({
            "reason": "initial plan",
            "steps": [{"id": "S", "objective": "Check the report", "expected_output": "x.csv"}],
            "deliverables": [{"path": "x.csv", "kind": "file", "required": True}],
        })
        responses = [
            Message(calls=[tool_call("plan", "update_plan", plan_args)]),
            Message(content="Report available."),
            Message(calls=[
                tool_call("forbidden", "write_file", '{"path":"x.csv","content":"overwritten"}'),
                tool_call("unrelated", "read_file", '{"path":"x.json"}'),
            ]),
            Message(content="PASS"),
        ]

        async def create(**kwargs):
            requests.append(kwargs)
            return SimpleNamespace(usage=None, choices=[SimpleNamespace(message=responses.pop(0), finish_reason="stop")])

        module = load_serve(create)
        session = FakeSession()
        session.instruction = "Verify x.csv as the required output."
        original = session.files["x.csv"]
        with TemporaryDirectory() as tmp, capture_runtime(module, tmp):
            outcome = await module.solve(session)
        self.assertIn("Independent verification was inconclusive", outcome)
        self.assertIn("x.csv: missing content inspection", outcome)
        self.assertEqual(session.files["x.csv"], original)
        self.assertIn("role is not allowed", str(requests[-1]["messages"]))

    async def test_concurrent_solve_calls_own_distinct_runtime_directories(self):
        module = load_serve(None)
        entered = asyncio.Event()
        paths = []

        async def run_task(session, runtime, executor, *args):
            paths.append(runtime)
            memory = executor.context.memory
            memory.initialize()
            memory.write(TEMPLATE + session.instruction)
            if len(paths) == 2:
                entered.set()
            await asyncio.wait_for(entered.wait(), 2)
            return memory.read()

        first, second = FakeSession(), FakeSession()
        first.instruction, second.instruction = "first task", "second task"
        with TemporaryDirectory() as tmp, capture_runtime(module, tmp) as (_, task_root):
            with patch.object(module, "_run_task", run_task):
                self.assertEqual(await asyncio.gather(module.solve(first), module.solve(second)),
                                 [TEMPLATE + "first task", TEMPLATE + "second task"])
            self.assertEqual(len(set(paths)), 2)
            self.assertEqual(list(task_root.iterdir()), [])

    async def test_runtime_cleanup_on_failure_and_cancellation(self):
        module = load_serve(None)
        with TemporaryDirectory() as tmp, capture_runtime(module, tmp) as (_, task_root):
            async def fail(*args):
                raise RuntimeError("original task failure")

            with patch.object(module, "_run_task", fail):
                with self.assertRaisesRegex(RuntimeError, "original task failure"):
                    await module.solve(FakeSession())
            self.assertEqual(list(task_root.iterdir()), [])

            started = asyncio.Event()

            async def pending(*args):
                started.set()
                await asyncio.Event().wait()

            with patch.object(module, "_run_task", pending):
                task = asyncio.create_task(module.solve(FakeSession()))
                await started.wait()
                task.cancel()
                with self.assertRaises(asyncio.CancelledError):
                    await task
            self.assertEqual(list(task_root.iterdir()), [])

    async def test_deferred_cleanup_waits_for_worker_and_cleanup_failure_preserves_result(self):
        module = load_serve(None)
        with TemporaryDirectory() as tmp, capture_runtime(module, tmp) as (_, task_root):
            path = task_root / "deferred"
            path.mkdir(parents=True)
            finished = asyncio.Event()
            worker = asyncio.create_task(finished.wait())
            module._release_task_directory(path, {worker})
            self.assertTrue(path.exists())
            finished.set()
            await worker
            await asyncio.sleep(0)
            self.assertFalse(path.exists())

            async def completed(*args):
                return "original result"

            with patch.object(module, "_run_task", completed), patch.object(
                module, "_remove_task_directory", side_effect=OSError("test cleanup failure"),
            ), self.assertLogs(level="WARNING") as captured:
                self.assertEqual(await module.solve(FakeSession()), "original result")
            self.assertIn("task runtime cleanup failed", str(captured.output))

    async def test_elapsed_budget_stops_later_tools_in_the_same_batch(self):
        requests = []
        clock = SimpleNamespace(now=100.)
        responses = [
            Message(calls=[
                tool_call("first", "write_file", '{"path":"one.txt","content":"one"}'),
                tool_call("second", "write_file", '{"path":"two.txt","content":"two"}'),
            ]),
            Message(content="Stopped with one deliverable."),
        ]

        async def create(**kwargs):
            requests.append(kwargs)
            return SimpleNamespace(usage=None, choices=[SimpleNamespace(message=responses.pop(0), finish_reason="stop")])

        class TimedSession(FakeSession):
            async def write_file(self, path, content, /):
                size = await super().write_file(path, content)
                clock.now += 4
                return size

        module = load_serve(create)
        session = TimedSession()
        registry = ToolRegistry()
        load_python_tools(registry, ["tools.builtin"])
        manager = ToolDiscoveryManager(registry, always_on_tool_names=["write_file"])
        with TemporaryDirectory() as tmp, patch("runtime_deadline.monotonic", lambda: clock.now):
            context = ContextManager(HistoryStore(Path(tmp) / "history.jsonl"))
            context.initialize({"role": "system", "content": "test"}, {"role": "user", "content": "test"})
            await module.run_agent_loop(
                session, context, manager.model_tools(), ToolExecutor(registry, ToolContext(session)),
                role="execution", max_duration_sec=5, wrap_up_sec=1, discovery_manager=manager,
            )
        self.assertIn("one.txt", session.files)
        self.assertNotIn("two.txt", session.files)
        self.assertIn("budget exhausted", str(requests[-1]["messages"]).lower())

    async def test_duplicate_side_effect_is_blocked_after_unknown_outcome(self):
        from runtime_deadline import OperationTimeout
        requests = []
        args = '{"path":"result.txt","content":"result"}'
        responses = [
            Message(calls=[tool_call("first", "write_file", args), tool_call("duplicate", "write_file", args)]),
            Message(content="Write outcome needs inspection."),
        ]

        class UncertainSession(FakeSession):
            writes = 0

            async def write_file(self, path, content, /):
                self.writes += 1
                await super().write_file(path, content)
                raise OperationTimeout(outcome_unknown=True)

        async def create(**kwargs):
            requests.append(kwargs)
            return SimpleNamespace(usage=None, choices=[SimpleNamespace(message=responses.pop(0), finish_reason="stop")])

        session = UncertainSession()
        module = load_serve(create)
        registry = ToolRegistry()
        load_python_tools(registry, ["tools.builtin"])
        names = ToolDiscoveryManager(registry, always_on_tool_names=["write_file"])
        with TemporaryDirectory() as tmp:
            context = ContextManager(HistoryStore(Path(tmp) / "history.jsonl"))
            context.initialize({"role": "system", "content": "sys"}, {"role": "user", "content": "task"})
            await module.run_agent_loop(session, context, names.model_tools(), ToolExecutor(registry, ToolContext(session)),
                                        role="execution", discovery_manager=names)
        self.assertEqual(session.writes, 1)
        self.assertIn("prior outcome is unknown", str(requests[-1]["messages"]))

    async def test_provider_overflow_masks_then_summarizes_without_replaying_tools(self):
        requests = []

        class Overflow(RuntimeError):
            status_code = 400
            code = "context_length_exceeded"

        async def create(**kwargs):
            requests.append(kwargs)
            index = len(requests)
            if index in (1, 2):
                raise Overflow("context length exceeded")
            message = Message(content="Checked evidence at 17.42 mm." if index == 3 else "Recovered.")
            return SimpleNamespace(usage=None, choices=[SimpleNamespace(message=message, finish_reason="stop")])

        module = load_serve(create)
        self.assertFalse(module.is_context_overflow(SimpleNamespace(status_code=400, code="bad_arg",
                                                                   body={"message": "max_output_tokens too high"})))
        session = FakeSession()
        registry = ToolRegistry()
        with TemporaryDirectory() as tmp:
            context = ContextManager(HistoryStore(Path(tmp) / "history.jsonl"),
                                     ContextConfig(context_budget=4_000, recent_budget=35, summary_budget=120))
            context.initialize({"role": "system", "content": "sys"}, {"role": "user", "content": "original task"})
            for index in range(4):
                call_id = str(index)
                context.record({"role": "assistant", "tool_calls": [tool_call(call_id, "read_file", '{"path":"x"}')]})
                record = context.record({"role": "tool", "tool_call_id": call_id, "content": "17.42 mm " + "A" * 600})
            context.record({"role": "assistant", "content": "Recent signed response.", "extra_content": {"signature": "kept"}})
            old_record = context.read_history(record)
            answer = await module.run_agent_loop(
                session, context, [module.PLAN_TOOL], ToolExecutor(registry, ToolContext(session)),
                role="execution", max_turns=6,
            )
            self.assertEqual(context.read_history(record), old_record)
        self.assertEqual(answer, "Recovered.")
        self.assertEqual(len(requests), 4)
        self.assertIn("Older tool result omitted", str(requests[1]["messages"]))
        self.assertEqual(requests[2]["tools"], [])
        self.assertIn("17.42 mm", str(requests[2]["messages"]))
        self.assertIn("history_summary", str(requests[3]["messages"]))
        self.assertIn("signature", str(requests[3]["messages"]))
        self.assertEqual(session.calls, [])

    async def test_normal_l3_uses_current_model_without_engineering_tools(self):
        requests = []

        async def create(**kwargs):
            requests.append(kwargs)
            message = Message(content="Earlier calculations reviewed." if not kwargs["tools"] else "Done.")
            return SimpleNamespace(usage=None, choices=[SimpleNamespace(message=message, finish_reason="stop")])

        module = load_serve(create)
        session = FakeSession()
        with TemporaryDirectory() as tmp:
            context = ContextManager(HistoryStore(Path(tmp) / "history.jsonl"),
                                     ContextConfig(context_budget=1200, recent_budget=60, summary_budget=80))
            context.initialize({"role": "system", "content": "sys"}, {"role": "user", "content": "task"})
            records = [context.record({"role": "assistant", "content": "evidence " + "B" * 650}) for _ in range(5)]
            context.record({"role": "assistant", "content": "Recent conclusion"})
            result = await module.run_agent_loop(
                session, context, [module.PLAN_TOOL], ToolExecutor(ToolRegistry(), ToolContext(session)),
                role="execution",
            )
            self.assertTrue(context.read_history(records[0])["content"].startswith("evidence"))
        self.assertEqual(result, "Done.")
        self.assertEqual(len(requests), 2)
        self.assertEqual(requests[0]["tools"], [])
        self.assertEqual(requests[0]["model"], requests[1]["model"])
        self.assertIn("history_summary", str(requests[1]["messages"]))


if __name__ == "__main__":
    unittest.main()
