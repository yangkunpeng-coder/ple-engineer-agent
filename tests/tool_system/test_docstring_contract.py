"""Keep every registered tool's Google-style parameter contract complete."""
import inspect
import unittest

from test_system import FakeSession
from tool_system.decorator import tool
from tool_system.errors import ToolDefinitionError
from tool_system.executor import ToolExecutor
from tool_system.loader import load_python_tools
from tool_system.registry import ToolRegistry
from tool_system.schema import build_spec, parse_docstring
from tool_system.types import ToolContext
from tools.bootstrap import TOOL_MODULES


class DocstringContractTests(unittest.IsolatedAsyncioTestCase):
    def test_all_registered_parameters_are_documented(self) -> None:
        registry = ToolRegistry()
        load_python_tools(registry, TOOL_MODULES)
        for spec in registry.get_all():
            with self.subTest(tool=spec.name):
                handler = spec.handler
                assert handler is not None
                params = set(inspect.signature(handler).parameters)
                description, docs, returns = parse_docstring(handler)
                self.assertTrue(description)
                self.assertTrue(returns)
                self.assertEqual(set(docs), params)
                self.assertTrue(all(docs.values()))
                visible = params - ({spec.context_parameter} if spec.context_parameter else set())
                self.assertEqual(set(spec.input_schema['properties']), visible)
                if spec.context_parameter:
                    self.assertNotIn(spec.context_parameter, spec.input_schema.get('required', []))

    def test_missing_and_blank_context_description_are_rejected(self) -> None:
        @tool
        async def incomplete(value: str, context: ToolContext) -> str:
            """Write a value.

            Args:
                value: Text to write.

            Returns:
                Bytes written as text.
            """
            return str(await context.session.write_file('test', value))

        with self.assertRaisesRegex(ToolDefinitionError, 'missing Args description for context'):
            build_spec(incomplete)

        @tool
        async def blank(context: ToolContext) -> str:
            """Read a value.

            Args:
                context:

            Returns:
                Text value.
            """
            return (await context.session.read_file('test')).decode()

        with self.assertRaisesRegex(ToolDefinitionError, 'missing Args description for context'):
            build_spec(blank)

    def test_duplicate_and_unknown_entries_are_rejected(self) -> None:
        @tool
        def duplicate(context: ToolContext) -> bool:
            """Check a session.

            Args:
                context: Injected context.
                context: Duplicate entry.

            Returns:
                Whether the injected session is truthy.
            """
            return bool(context.session)

        @tool
        def unknown(context: ToolContext) -> bool:
            """Check a session.

            Args:
                context: Injected context.
                stale_name: Obsolete parameter.

            Returns:
                Whether the injected session is truthy.
            """
            return bool(context.session)

        with self.assertRaisesRegex(ToolDefinitionError, 'duplicate Args entry: context'):
            build_spec(duplicate)
        with self.assertRaisesRegex(ToolDefinitionError, 'unknown Args entries'):
            build_spec(unknown)

    async def test_context_documentation_does_not_expose_injected_argument(self) -> None:
        @tool
        async def injected(value: str, *, task_context: ToolContext) -> str:
            """Write a value.

            Args:
                value: Text to write.
                task_context: Harness-injected context for TaskBridge file I/O;
                    not supplied in LLM tool arguments.

            Returns:
                Bytes written as text.
            """
            return str(await task_context.session.write_file('docstring-test', value))

        spec = build_spec(injected)
        self.assertEqual(spec.context_parameter, 'task_context')
        self.assertEqual(set(spec.input_schema['properties']), {'value'})
        self.assertEqual(spec.input_schema['required'], ['value'])
        registry = ToolRegistry()
        registry.register(spec)
        session = FakeSession()
        executor = ToolExecutor(registry, ToolContext(session))
        rejected = await executor.execute('injected', {'value': 'wrong', 'task_context': {}})
        self.assertFalse(rejected.ok)
        self.assertNotIn('docstring-test', session.files)
        result = await executor.execute('injected', {'value': 'hello'})
        self.assertTrue(result.ok, result.content)
        self.assertEqual(result.content, '5')
        self.assertEqual(session.files['docstring-test'], b'hello')
