"""Restricted task I/O and deliverable coverage regressions."""
import asyncio
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

import taskbridge
from agent_control import PlanState
from tool_system.types import ToolResult
from verification import EvidenceLedger, InspectedPath, ReadOnlySession


class LocalTask:
    """Exercise the bridge command contract with only disposable task files."""

    def __init__(self, workdir: Path):
        self.workdir = str(workdir)
        self.commands = []
        self.reads = []

    async def exec(self, command):
        self.commands.append(command)
        proc = await asyncio.create_subprocess_exec(
            "/bin/bash", "-c", command, cwd=self.workdir,
            stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.STDOUT,
        )
        output, _ = await asyncio.wait_for(proc.communicate(), 5)
        return {"exit_code": proc.returncode, "output": output.decode(), "timed_out": False}

    async def read_file(self, path):
        self.reads.append(path)
        return Path(path).read_bytes()

    async def log(self, text):
        pass


@unittest.skipUnless(Path("/bin/bash").is_file(), "TaskBridge uses Linux Bash")
class InspectionSessionTests(unittest.IsolatedAsyncioTestCase):
    async def test_fixed_command_and_in_scope_reads(self):
        with TemporaryDirectory() as directory:
            root = Path(directory)
            source = root / "report with space.txt"
            source.write_text("deliverable data\n", encoding="utf-8")
            session = LocalTask(root)
            inspection = ReadOnlySession(session, session.workdir)
            result = await inspection.exec("cat 'report with space.txt'")
            self.assertEqual(result["exit_code"], 0)
            self.assertEqual(result["output"], "deliverable data\n")
            self.assertEqual(inspection.command_paths, (str(source),))
            self.assertNotEqual(session.commands[-1], "cat 'report with space.txt'")
            self.assertEqual(await inspection.read_file(str(source)), b"deliverable data\n")
            self.assertEqual(inspection.read_paths, [str(source)])
            self.assertEqual(session.reads, [])

    async def test_scoped_file_read_reassembles_truncated_binary_chunks(self):
        class OutputLimitedTask(LocalTask):
            async def exec(self, command):
                result = await super().exec(command)
                maximum = 4_000
                if len(result["output"]) > maximum:
                    return {**result, "output": result["output"][:maximum], "truncated": True}
                return result

        with TemporaryDirectory() as directory:
            root = Path(directory)
            path = root / "binary.dat"
            data = bytes(range(256)) * 35
            path.write_bytes(data)
            session = OutputLimitedTask(root)
            inspection = ReadOnlySession(session, session.workdir)
            self.assertEqual(await inspection.read_file("binary.dat"), data)
            self.assertGreater(len(session.commands), 2)
            self.assertEqual(session.reads, [])

    async def test_rejects_outside_files_and_symlinks(self):
        with TemporaryDirectory() as directory:
            parent = Path(directory)
            root = parent / "task"
            root.mkdir()
            external = parent / "external.txt"
            external.write_text("outside workspace", encoding="utf-8")
            (root / "link.txt").symlink_to(external)
            session = LocalTask(root)
            inspection = ReadOnlySession(session, session.workdir)
            for filename in ("../external.txt", "link.txt", str(external)):
                with self.subTest(filename=filename):
                    with self.assertRaises(taskbridge.TaskError):
                        await inspection.read_file(filename)
            self.assertEqual(session.reads, [])
            with self.assertRaises(taskbridge.TaskError):
                await inspection.probe(["link.txt"], allow_missing=True)
            result = await inspection.exec("cat link.txt")
            self.assertNotEqual(result["exit_code"], 0)
            self.assertNotIn("outside workspace", result["output"])
            with self.assertRaises(taskbridge.TaskError):
                await inspection.write_file("new.txt", "unapproved")
            self.assertFalse((root / "new.txt").exists())


class EvidenceTests(unittest.TestCase):
    def setUp(self):
        self.plan = PlanState()
        self.plan.update({
            "reason": "deliver report",
            "steps": [{"id": "S", "objective": "Deliver report", "expected_output": "Report"}],
            "deliverables": [
                {"path": "output", "kind": "directory", "required": True, "members": ["report.pdf", "table.csv"],
                 "inspection_level": "complete"},
            ],
        })
        self.paths = {
            "output": InspectedPath("/task/output", "directory"),
            "output/report.pdf": InspectedPath("/task/output/report.pdf", "file"),
            "output/table.csv": InspectedPath("/task/output/table.csv", "file"),
        }

    def test_requires_matching_paths_and_depth_at_current_revision(self):
        evidence = EvidenceLedger(self.plan.version)
        evidence.record("read_file", {"path": "other"}, ToolResult(True, "example"), ["/task/other"])
        evidence.record("read_file", {"path": "output/table.csv"}, ToolResult(True, "rows"),
                        ["/task/output/table.csv"])
        evidence.record("read_pdf_pages", {"path": "output/report.pdf"}, ToolResult(True, '{"next_page":2}'),
                        ["/task/output/report.pdf"])
        self.assertTrue(evidence.gaps(self.plan, self.paths))
        evidence.record(
            "read_pdf_pages", {"path": "output/report.pdf"},
            ToolResult(True, '{"page_count":1,"next_page":null,"pages":[{"page":1,"char_offset":0,'
                             '"next_char_offset":null,"no_text_layer_detected":false}]}'),
            ["/task/output/report.pdf"],
        )
        self.assertEqual(evidence.gaps(self.plan, self.paths), [])
        self.plan.version += 1
        self.assertTrue(evidence.gaps(self.plan, self.paths))

    def test_failed_and_non_file_commands_are_not_inspection(self):
        evidence = EvidenceLedger(self.plan.version)
        evidence.record("bash", {"command": "pwd"}, ToolResult(True, "/task"), [])
        evidence.record("bash", {"command": "cat out"}, ToolResult(False, "exit code 1"), [],
                        command_paths=["/task/out"], command_level="complete")
        evidence.record("search_pdf_text", {"path": "out"}, ToolResult(True, '{"error":"bad offset"}'),
                        ["/task/out"])
        self.assertEqual(evidence.records, [])

    def test_failed_csv_validation_remains_a_gap_after_raw_file_read(self):
        evidence = EvidenceLedger(self.plan.version)
        path = "/task/output/table.csv"
        arguments = {"path": "output/table.csv", "required_columns": ["value"]}
        evidence.record("validate_csv", arguments, ToolResult(True, '{"valid":false,"issue_count":1}'), [path])
        evidence.record("read_file", {"path": "output/table.csv"}, ToolResult(True, "other\n3"), [path])
        self.assertIn("output/table.csv: unresolved validation failure", evidence.gaps(self.plan, self.paths))
        evidence.record("validate_csv", arguments, ToolResult(True, '{"valid":true,"issue_count":0}'), [path])
        self.assertNotIn("output/table.csv: unresolved validation failure", evidence.gaps(self.plan, self.paths))
