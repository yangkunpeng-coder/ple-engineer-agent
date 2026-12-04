"""Regression checks for the WarningFix type boundaries (no live API calls)."""
import inspect
import unittest
from dataclasses import replace


from support import expect_dict
from test_system import FakeSession
from tool_system.decorator import tool
from tool_system.errors import ToolDefinitionError
from tool_system.executor import ToolExecutor
from tool_system.registry import ToolRegistry
from tool_system.schema import build_spec
from tool_system.types import ToolContext, ToolResult, ToolSession, ToolSpec
from tools.verification.test_matrix import TestObservation


class TypeContractTests(unittest.IsolatedAsyncioTestCase):
    def test_decorator_preserves_identity_signature_and_schema(self) -> None:
        def add(value: int, *, extra: int = 1) -> dict[str, int]:
            """Add integers.

            Args:
                value: First integer.
                extra: Second integer.

            Returns:
                Sum.
            """
            return {"sum": value + extra}

        signature = inspect.signature(add)
        self.assertIs(tool(add), add)
        marked = tool(name="typed_add")(add)
        self.assertIs(marked, add)
        self.assertEqual(inspect.signature(marked), signature)
        self.assertEqual(marked(3, extra=4), {"sum": 7})
        spec = build_spec(marked)
        self.assertEqual(spec.name, "typed_add")
        self.assertEqual(spec.input_schema["properties"]["value"]["type"], "integer")
        self.assertEqual(spec.input_schema["properties"]["extra"]["default"], 1)

    async def test_executor_dispatch_sync_and_async(self) -> None:
        @tool
        def synchronous(value: int) -> dict[str, int]:
            """Double an integer.

            Args:
                value: Integer.

            Returns:
                Doubled integer.
            """
            return {"value": 2 * value}

        @tool(name="asynchronous")
        async def write(value: str, context: ToolContext) -> str:
            """Write a UTF-8 test value.

            Args:
                value: Text.
                context: Harness-injected session used to write the test file.

            Returns:
                Bytes written.
            """
            return str(await context.session.write_file("typed", value))

        session = FakeSession()
        typed_session: ToolSession = session
        registry = ToolRegistry()
        registry.register(build_spec(synchronous))
        registry.register(build_spec(write))
        executor = ToolExecutor(registry, ToolContext(typed_session))
        self.assertEqual((await executor.execute("synchronous", {"value": 3})).content, '{"value": 6}')
        self.assertEqual((await executor.execute("asynchronous", {"value": "é"})).content, "2")
        self.assertEqual(await typed_session.read_file("typed"), "é".encode())
        self.assertFalse((await executor.execute("synchronous", [])).ok)
        self.assertFalse((await executor.execute("synchronous", {"value": "3"})).ok)

    async def test_incomplete_spec_is_rejected_at_both_boundaries(self) -> None:
        @tool
        def answer() -> str:
            """Return a value.

            Returns:
                Text.
            """
            return "ok"

        spec = build_spec(answer)
        for broken in (replace(spec, handler=None), replace(spec, input_model=None)):
            with self.assertRaises(ToolDefinitionError):
                ToolRegistry().register(broken)

            class BrokenRegistry(ToolRegistry):
                def __init__(self, malformed: ToolSpec) -> None:
                    super().__init__()
                    self.malformed = malformed

                def get(self, name: str) -> ToolSpec:
                    return self.malformed

            # A malformed spec should produce a controlled error even if it
            # reaches the executor without passing registry registration.
            result = await ToolExecutor(BrokenRegistry(broken), ToolContext(FakeSession())).execute("answer", {})
            self.assertFalse(result.ok)
            self.assertIn("ToolDefinitionError", result.content)

    def test_model_marker_does_not_become_a_schema_field(self) -> None:
        self.assertFalse(TestObservation.__test__)
        self.assertNotIn("__test__", TestObservation.model_fields)
        self.assertNotIn("__test__", TestObservation.model_json_schema()["properties"])

    def test_expect_dict_preserves_error_message(self) -> None:
        self.assertEqual(expect_dict({"value": 1}), {"value": 1})
        with self.assertRaisesRegex(AssertionError, "invalid input"):
            expect_dict(ToolResult(False, "invalid input"))

    async def test_fake_session_binary_and_utf8_contract(self) -> None:
        session: ToolSession = FakeSession()
        self.assertEqual(await session.write_file("bytes", b"\x00\xff"), 2)
        self.assertEqual(await session.read_file("bytes"), b"\x00\xff")
        self.assertEqual(await session.write_file("text", "工程"), 6)
        self.assertEqual(await session.read_file("text"), "工程".encode())
