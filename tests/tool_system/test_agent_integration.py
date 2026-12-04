"""Exercise execution, verification and repair without live model calls."""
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
from tool_system.loader import load_python_tools
from tool_system.registry import ToolRegistry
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


class AgentIntegrationTests(unittest.IsolatedAsyncioTestCase):
    async def test_execution_plan_tools_and_independent_verification(self):
        requests = []
        full_memory = TEMPLATE + "x" * (HARD_LIMIT_BYTES - len(TEMPLATE))
        plan_args = json.dumps({
            "reason": "initial plan",
            "steps": [{
                "id": "S1",
                "objective": "Exercise registered tools",
                "expected_output": "Tool results and a final summary",
            }],
        })

        async def create(**kwargs):
            requests.append({**kwargs, "messages": list(kwargs["messages"])})
            if len(requests) == 1:
                message = Message(calls=[tool_call("plan", "update_plan", plan_args)])
            elif len(requests) == 2:
                calls = [
                    tool_call("calc", "calculate_statistics", '{"values":[1,3]}'),
                    tool_call("mcp", "mcp_apps_echo", '{"text":"hello"}'),
                    tool_call("bad", "read_file", "[]"),
                    tool_call("initial", "memory_read", "{}"),
                    tool_call("save", "memory_write", json.dumps({"content": full_memory})),
                    tool_call("recall", "memory_read", "{}"),
                ]
                message = Message(calls=calls)
            elif len(requests) == 3:
                message = Message(content="done")
            elif len(requests) == 4:
                message = Message(calls=[tool_call("verify-read", "read_file", '{"path":"x.json"}')])
            else:
                message = Message(content="PASS")
            return SimpleNamespace(
                usage=None,
                choices=[SimpleNamespace(message=message, finish_reason="stop")],
            )

        module = load_serve(create)
        session = FakeSession(mcp=True)
        session.workdir = "/filesystem"
        session.instruction = "Test the tools"
        with TemporaryDirectory() as tmp:
            path = Path(tmp) / "runtime" / "memory" / "MEMORY.md"
            path.parent.mkdir(parents=True)
            path.write_text("previous run", encoding="utf-8")
            with patch.object(module, "MEMORY_PATH", path):
                self.assertEqual(await module.solve(session), "done")
                self.assertEqual(path.read_text(encoding="utf-8"), full_memory)
                archive = path.parent.parent / "context" / "history.jsonl"
                records = [
                    json.loads(line)
                    for line in archive.read_text(encoding="utf-8").splitlines()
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
                self.assertEqual(path.read_text(encoding="utf-8"), full_memory)

                verification_archive = path.parent.parent / "context" / "verification_history.jsonl"
                self.assertTrue(verification_archive.exists())

        self.assertEqual(len(requests), 5)
        self.assertTrue(all(request["reasoning_effort"] == "max" for request in requests))
        self.assertEqual(len(requests[0]["tools"]), 129)  # 126 Python + 2 MCP + update_plan
        self.assertEqual(requests[0]["tools"], requests[1]["tools"])
        self.assertEqual(requests[1]["tools"], requests[2]["tools"])
        execution_results = {
            message["tool_call_id"]: message["content"]
            for message in requests[2]["messages"]
            if message["role"] == "tool"
        }
        self.assertEqual(json.loads(execution_results["calc"])["mean"], 2)
        self.assertIn("hello", execution_results["mcp"])
        self.assertIn("not a JSON object", execution_results["bad"])
        self.assertEqual(execution_results["initial"], TEMPLATE)
        self.assertIn("Memory saved", execution_results["save"])
        self.assertEqual(execution_results["recall"], full_memory)
        self.assertIn("memory_read", requests[0]["messages"][0]["content"])

        verifier_names = {tool["function"]["name"] for tool in requests[3]["tools"]}
        self.assertIn("read_file", verifier_names)
        self.assertIn("bash", verifier_names)
        self.assertNotIn("write_file", verifier_names)
        self.assertNotIn("update_plan", verifier_names)
        self.assertFalse(any(name.startswith("mcp_") for name in verifier_names))

    async def test_verification_failure_returns_to_execution_then_passes(self):
        requests = []
        plan_args = json.dumps({
            "reason": "initial plan",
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
            path = Path(tmp) / "runtime" / "memory" / "MEMORY.md"
            path.parent.mkdir(parents=True)
            with patch.object(module, "MEMORY_PATH", path):
                result = await module.solve(session)
                self.assertEqual(result, "Repaired x.txt")
                self.assertEqual(session.files["x.txt"], b"repaired deliverable")
                self.assertEqual(session.final_message, "Repaired x.txt")
                self.assertTrue(any("verification fail" in log for log in session.logs))
                self.assertTrue(any("verification pass" in log for log in session.logs))
                archive = path.parent.parent / "context" / "history.jsonl"
                records = [json.loads(line)["message"] for line in archive.read_text(encoding="utf-8").splitlines()]
                self.assertTrue(any(
                    message.get("role") == "user" and "independent Verification Agent" in message.get("content", "")
                    for message in records
                ))
        self.assertEqual(len(requests), 10)
        self.assertIn("register an initial plan", json.dumps(requests[1]["messages"]))
        self.assertIn("independent Verification Agent", json.dumps(requests[7]["messages"]))
        self.assertNotIn("write_file", {tool["function"]["name"] for tool in requests[4]["tools"]})


if __name__ == "__main__":
    unittest.main()
