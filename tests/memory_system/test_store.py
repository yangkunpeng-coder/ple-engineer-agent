"""Test local Markdown storage without a model or TaskBridge session."""
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from memory_system.store import HARD_LIMIT_BYTES, TEMPLATE, MemoryStore, MemoryStoreError


class MemoryStoreTests(unittest.TestCase):
    def setUp(self) -> None:
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.store = MemoryStore(Path(tmp.name) / "memory" / "MEMORY.md")
        self.store.initialize()

    def test_initialization_and_reset(self) -> None:
        self.assertEqual(self.store.read(), TEMPLATE)
        self.store.write(TEMPLATE + "- previous run\n")
        self.store.initialize()
        self.assertEqual(self.store.read(), TEMPLATE)

    def test_exact_utf8_roundtrip(self) -> None:
        text = (TEMPLATE + "工程 café\n").replace("\n", "\r\n")
        self.assertEqual(self.store.write(text), len(text.encode("utf-8")))
        self.assertEqual(self.store.read(), text)
        self.assertEqual(self.store.path.read_bytes(), text.encode())

    def test_update_insert_replace_delete(self) -> None:
        self.store.update("## STATE", "## STATE\n- pending")
        self.store.update("pending", "verified")
        self.assertIn("- verified", self.store.read())
        self.store.update("\n- verified", "")
        self.assertEqual(self.store.read(), TEMPLATE)

    def test_invalid_updates_do_not_mutate(self) -> None:
        original = TEMPLATE + "aaa\nrepeated repeated\n"
        self.store.write(original)
        for old, new in [("", "x"), ("absent", "x"), ("repeated", "x"),
                         ("aa", "x"), ("## TASK", "## OTHER"), ("aaa", "中" * HARD_LIMIT_BYTES)]:
            with self.subTest(old=old), self.assertRaises(MemoryStoreError):
                self.store.update(old, new)
            self.assertEqual(self.store.read(), original)

    def test_structure_validation(self) -> None:
        for invalid in ["", TEMPLATE.replace("## STATE", "## OTHER"),
                        TEMPLATE + "## TASK\n", TEMPLATE.replace("## TASK", "## TASKS"),
                        TEMPLATE.replace("## KNOWLEDGE", "```\n## KNOWLEDGE\n```"),
                        TEMPLATE + "```\n", TEMPLATE + "\ud800"]:
            with self.subTest(invalid=repr(invalid)), self.assertRaises(MemoryStoreError):
                self.store.write(invalid)
            self.assertEqual(self.store.read(), TEMPLATE)
        valid = TEMPLATE + "### Example\n```markdown\n## TASK\n```\n"
        self.store.write(valid)
        self.assertEqual(self.store.read(), valid)

    def test_byte_limit_exact_and_multibyte(self) -> None:
        padding = HARD_LIMIT_BYTES - len(TEMPLATE.encode())
        text = TEMPLATE + "中" * (padding // 3) + "a" * (padding % 3)
        self.assertEqual(self.store.write(text), HARD_LIMIT_BYTES)
        with self.assertRaisesRegex(MemoryStoreError, "exceeds"):
            self.store.write(text + "a")
        self.assertEqual(self.store.read(), text)

    def test_atomic_replace_failure(self) -> None:
        with patch("memory_system.store.os.replace", side_effect=OSError("simulated failure")):
            with self.assertRaises(OSError):
                self.store.write(TEMPLATE + "new text\n")
        self.assertEqual(self.store.read(), TEMPLATE)
        self.assertEqual(list(self.store.path.parent.iterdir()), [self.store.path])

    def test_concurrent_updates_are_serialized(self) -> None:
        self.store.write(TEMPLATE + "item-A\nitem-B\n")
        with ThreadPoolExecutor(max_workers=2) as pool:
            a = pool.submit(self.store.update, "item-A", "done-A")
            b = pool.submit(self.store.update, "item-B", "done-B")
            a.result()
            b.result()
        self.assertTrue(self.store.read().endswith("done-A\ndone-B\n"))

    def test_separate_stores(self) -> None:
        other = MemoryStore(self.store.path.parent / "other.md")
        other.initialize()
        self.store.write(TEMPLATE + "private task state\n")
        self.assertEqual(other.read(), TEMPLATE)
