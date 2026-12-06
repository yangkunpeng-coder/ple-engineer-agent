import unittest

from agent_control import (
    PLAN_TOOL,
    PlanState,
    build_verification_prompt,
    is_read_only_shell_command,
    parse_verification_verdict,
)


class PlanStateTests(unittest.TestCase):
    def test_update_and_replan_increment_version(self):
        state = PlanState()
        first = state.update({
            "reason": "initial plan",
            "deliverables": [{"path": "output/result.txt", "kind": "file", "required": True}],
            "steps": [
                {"id": "S1", "objective": "Inspect inputs", "expected_output": "Input summary"},
                {"id": "S2", "objective": "Create deliverable", "expected_output": "Output file"},
            ],
        })
        self.assertIn("Plan V1 recorded", first)
        self.assertEqual(state.version, 1)
        self.assertEqual(len(state.steps), 2)

        state.update({
            "reason": "The initial format is unsupported; revise remaining work",
            "deliverables": [],
            "steps": [
                {"id": "S2A", "objective": "Use an alternate writer", "expected_output": "Output file"},
            ],
        })
        self.assertEqual(state.version, 2)
        self.assertIn("alternate writer", state.render())
        self.assertEqual(state.deliverables, ())

    def test_rejects_invalid_plan_without_mutating_state(self):
        state = PlanState()
        invalid = {
            "reason": "initial",
            "deliverables": [],
            "steps": [
                {"id": "S1", "objective": "One", "expected_output": "A"},
                {"id": "S1", "objective": "Duplicate", "expected_output": "B"},
            ],
        }
        with self.assertRaisesRegex(ValueError, "duplicate"):
            state.update(invalid)
        self.assertEqual(state.version, 0)
        self.assertEqual(state.steps, [])

    def test_plan_tool_schema_is_internal_control_tool(self):
        function = PLAN_TOOL["function"]
        self.assertEqual(function["name"], "update_plan")
        self.assertEqual(function["parameters"]["required"], ["reason", "steps", "deliverables"])

    def test_verification_prompt_keeps_original_task_and_summary_separate(self):
        state = PlanState()
        state.update({
            "reason": "initial",
            "deliverables": [{"path": "report.pdf", "kind": "file", "required": True}],
            "steps": [{"id": "S1", "objective": "Create report", "expected_output": "report.pdf"}],
        })
        prompt = build_verification_prompt("Original requirements", state, "Created report.pdf")
        self.assertIn("Original task requirements (authoritative)", prompt)
        self.assertIn("Created report.pdf", prompt)
        self.assertIn("Plan version: V1", prompt)

    def test_invalid_or_missing_manifest_never_replaces_the_plan(self):
        state = PlanState()
        plan = {"reason": "initial", "steps": [{"id": "s1", "objective": "Check", "expected_output": "Result"}]}
        valid = {"path": "out/result.txt", "kind": "file", "required": True}
        state.update({**plan, "deliverables": [valid]})
        for manifest in (
            None,
            [{**valid, "path": "/out/result.txt"}],
            [{**valid, "path": "out/../result.txt"}],
            [valid, {**valid, "path": "out/./result.txt"}],
            [{"path": "out", "kind": "directory", "required": True}],
        ):
            with self.subTest(manifest=manifest):
                with self.assertRaises(ValueError):
                    state.update({**plan, "deliverables": manifest})
        with self.assertRaises(ValueError):
            state.update(plan)
        self.assertEqual(state.version, 1)
        self.assertEqual(state.deliverables[0].path, "out/result.txt")


class VerificationVerdictTests(unittest.TestCase):
    def test_pass_requires_exact_standalone_verdict(self):
        self.assertEqual(parse_verification_verdict("PASS").status, "pass")
        self.assertEqual(parse_verification_verdict("**PASS**").status, "pass")
        self.assertEqual(parse_verification_verdict("PASS\nLooks good").status, "uncertain")

    def test_fail_requires_actionable_feedback(self):
        verdict = parse_verification_verdict("FAIL\n1. Missing required schedule.\n2. File is empty.")
        self.assertEqual(verdict.status, "fail")
        self.assertIn("Missing required schedule", verdict.feedback)
        self.assertEqual(parse_verification_verdict("FAIL").status, "uncertain")

    def test_unstructured_response_is_inconclusive(self):
        self.assertEqual(parse_verification_verdict("The work seems fine.").status, "uncertain")
        self.assertEqual(parse_verification_verdict("").status, "uncertain")


class ReadOnlyShellTests(unittest.TestCase):
    def test_allows_simple_inspection_commands(self):
        for command in (
            "pwd",
            "ls -la /filesystem",
            "find /filesystem -maxdepth 2 -type f",
            "file model.ifc",
            "pdftotext -layout report.pdf -",
            "unzip -l package.zip",
        ):
            with self.subTest(command=command):
                self.assertTrue(is_read_only_shell_command(command))

    def test_rejects_executable_path_substitution(self):
        for command in ("./cat input.txt", "/tmp/cat input.txt", "/bin/cat input.txt", r".\\cat input.txt"):
            with self.subTest(command=command):
                self.assertFalse(is_read_only_shell_command(command))

    def test_rejects_mutation_and_shell_composition(self):
        for command in (
            "rm -rf output",
            "ls -la; rm -rf output",
            "find . -delete",
            "find . -exec rm {} \\;",
            "python -c 'open(\"x\", \"w\").write(\"bad\")'",
            "pdftotext report.pdf output.txt",
            "unzip package.zip -d output",
            "cat input.txt > output.txt",
        ):
            with self.subTest(command=command):
                self.assertFalse(is_read_only_shell_command(command))

    def test_rejects_unsupported_options_and_path_syntax(self):
        for command in ("ls --unknown .", "cat ../output.txt", "cat *.txt", "tail -f log.txt",
                        "find . -maxdepth 99", "grep -r needle ."):
            with self.subTest(command=command):
                self.assertFalse(is_read_only_shell_command(command))


if __name__ == "__main__":
    unittest.main()
