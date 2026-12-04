"""Memory uses the real registry, schema and executor, but no task file I/O."""
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from memory_system.store import HARD_LIMIT_BYTES, SOFT_LIMIT_BYTES, TEMPLATE, MemoryStore
from test_system import FakeSession
from tool_system.executor import ToolExecutor
from tool_system.loader import load_python_tools
from tool_system.registry import ToolRegistry
from tool_system.types import ToolContext


class MemoryToolTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self) -> None:
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.store = MemoryStore(Path(tmp.name) / "MEMORY.md")
        self.store.initialize()
        self.registry = ToolRegistry()
        load_python_tools(self.registry, ("tools.memory",))
        self.session = FakeSession()
        self.executor = ToolExecutor(self.registry, ToolContext(self.session, self.store))

    async def test_schema_and_context(self) -> None:
        for name, expected in [("memory_read", set()), ("memory_write", {"content"}),
                               ("memory_update", {"old_str", "new_str"})]:
            spec = self.registry.get(name)
            self.assertEqual(set(spec.input_schema["properties"]), expected)
            self.assertEqual(set(spec.input_schema.get("required", [])), expected)
        result = await self.executor.execute("memory_read", {"path": "/other"})
        self.assertFalse(result.ok)
        self.assertFalse((await self.executor.execute("memory_write", {"content": 7})).ok)

    async def test_roundtrip_and_no_task_file_writes(self) -> None:
        files = self.session.files.copy()
        self.assertEqual((await self.executor.execute("memory_read", {})).content, TEMPLATE)
        result = await self.executor.execute("memory_write", {"content": TEMPLATE + "pending\n"})
        self.assertTrue(result.ok, result.content)
        result = await self.executor.execute("memory_update", {"old_str": "pending", "new_str": "verified"})
        self.assertTrue(result.ok, result.content)
        self.assertEqual((await self.executor.execute("memory_read", {})).content, TEMPLATE + "verified\n")
        self.assertEqual(self.session.files, files)

    async def test_errors_and_size_reminder(self) -> None:
        text = TEMPLATE + "x" * (SOFT_LIMIT_BYTES - len(TEMPLATE))
        saved = await self.executor.execute("memory_write", {"content": text})
        self.assertTrue(saved.ok)
        self.assertIn("Consolidate", saved.content)
        for name, args, message in [
            ("memory_update", {"old_str": "missing", "new_str": "x"}, "not found"),
            ("memory_update", {"old_str": "xx", "new_str": "y"}, "more than once"),
            ("memory_write", {"content": TEMPLATE + "x" * HARD_LIMIT_BYTES}, "exceeds"),
        ]:
            result = await self.executor.execute(name, args)
            self.assertFalse(result.ok)
            self.assertIn(message, result.content)
            self.assertEqual(self.store.read(), text)

    async def test_missing_store(self) -> None:
        executor = ToolExecutor(self.registry, ToolContext(self.session))
        for name, args in [("memory_read", {}), ("memory_write", {"content": TEMPLATE}),
                           ("memory_update", {"old_str": "a", "new_str": "b"})]:
            result = await executor.execute(name, args)
            self.assertFalse(result.ok)
            self.assertIn("not initialized", result.content)
