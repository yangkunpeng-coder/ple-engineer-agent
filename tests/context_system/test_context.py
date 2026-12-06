"""Deterministic context tests; no model calls or competition task data."""
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from context_system import ContextConfig, ContextError, ContextManager, ContextStatus, HistoryError, HistoryStore
from context_system.budget import TokenBudget


class ContextTests(unittest.TestCase):
    def setUp(self):
        self.tmp = TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.path = Path(self.tmp.name) / 'history.jsonl'
        self.config = ContextConfig(context_budget=1200, recent_budget=60,
                                    tool_output_limit=200, summary_budget=120)
        self.ctx = ContextManager(HistoryStore(self.path), self.config)
        self.ctx.initialize({'role': 'system', 'content': 'system'}, {'role': 'user', 'content': 'original task'})

    def call(self, name, content, *, preserve=False):
        signature = {'thought_signature': f'signed-{name}'}
        turn = {'role': 'assistant', 'tool_calls': [{'id': name, 'type': 'function',
                'function': {'name': 'read_file', 'arguments': '{}'}, 'extra_content': signature}]}
        aid = self.ctx.record(turn)
        rid = self.ctx.record({'role': 'tool', 'tool_call_id': name, 'content': content}, preserve_result=preserve)
        return aid, rid, turn

    def test_archive_before_truncate_and_isolation(self):
        text = 'HEAD' + '工程' * 1000 + 'TAIL'
        aid, rid, turn = self.call('a', text)
        view = self.ctx.build()
        self.assertEqual(view[2], turn)
        self.assertLessEqual(self.ctx.budget.text(view[3]['content']), 200)
        self.assertIn('HEAD', view[3]['content'])
        self.assertTrue(view[3]['content'].endswith('TAIL'))
        self.assertEqual(self.ctx.read_history(rid)['content'], text)
        self.assertEqual(self.ctx.read_history(aid), turn)
        view[2]['tool_calls'].clear()
        self.assertEqual(self.ctx.build()[2], turn)
        self.ctx.initialize({'role': 'system', 'content': 'new'}, {'role': 'user', 'content': 'next'})
        self.assertEqual(len(self.path.read_text().splitlines()), 2)
        with self.assertRaises(HistoryError):
            self.ctx.read_history(rid)

    def test_mask_preserves_protocol_and_memory_snapshot(self):
        a, r, turn = self.call('old', 'A' * 4000)
        self.call('recent', 'B' * 4000)
        self.assertEqual(self.ctx.mask([], 'must retain 12 mm', force=True), 1)
        view = self.ctx.build('must retain 12 mm')
        self.assertEqual(view[0]['content'], 'system')
        self.assertEqual(view[1]['content'], 'original task')
        self.assertIn('must retain 12 mm', view[2]['content'])
        self.assertEqual(view[3], turn)
        self.assertEqual(view[4]['tool_call_id'], 'old')
        self.assertIn(f'archive record {r}', view[4]['content'])
        self.assertNotIn('omitted', view[-1]['content'])
        self.assertEqual(self.ctx.read_history(r)['content'], 'A' * 4000)
        self.assertNotIn('must retain 12 mm', str(self.ctx.build('new memory')))

    def test_execution_plan_and_working_memory_have_distinct_budgeted_fields(self):
        plan = "Produce a report. " * 20
        memory = "Measured 17.42 mm at station M."
        view = self.ctx.build(memory, execution_plan=plan)
        data = json.loads(view[2]["content"].split("\n", 1)[1])
        self.assertEqual(data, {"execution_plan": plan, "working_memory": memory})
        self.assertGreater(self.ctx.assess([], memory, execution_plan=plan).tokens,
                           self.ctx.assess([], memory).tokens)
        self.assertNotIn("execution_plan", self.ctx.build(memory)[2]["content"])

    def test_full_memory_read_protected_at_insertion(self):
        self.call('memory', 'x' * 16384, preserve=True)
        self.assertEqual(self.ctx.build()[-1]['content'], 'x' * 16384)
        self.assertEqual(self.ctx.mask([], force=True), 0)

    def test_summary_uses_raw_and_rolls_forward(self):
        first = 'PREFIX ' + 'x' * 800 + ' EXACT 17.42 mm ' + 'y' * 800 + ' END'
        # Several old groups so the summary reduces even an already masked view.
        ids = [self.call('old'+str(i), first)[1] for i in range(5)]
        self.call('latest', 'z' * 600)
        self.ctx.mask([], force=True)
        plan = self.ctx.prepare_summary(input_budget=1200)
        self.assertIsNotNone(plan)
        self.assertIn(ids[0], plan.covered_ids)
        payload = json.loads(plan.messages[-1]['content'])
        self.assertIn('EXACT 17.42 mm', str(payload))
        self.assertNotIn('Older tool result omitted', str(payload))
        before = self.path.read_bytes()
        self.ctx.apply_summary(plan, '17.42 mm; old measurements reviewed.')
        self.assertEqual(self.path.read_bytes(), before)
        self.assertIn('17.42 mm', self.ctx.build()[2]['content'])
        self.assertEqual(self.ctx.build()[-1]['tool_call_id'], 'latest')
        self.call('next', 'w' * 600)
        second = self.ctx.prepare_summary(input_budget=1200)
        self.assertIsNotNone(second)
        self.assertIn('17.42 mm; old measurements reviewed.', second.messages[-1]['content'])

    def test_summary_rejects_empty_large_and_stale_without_mutation(self):
        for i in range(3): self.call(str(i), 'x' * 600)
        plan = self.ctx.prepare_summary()
        self.assertIsNotNone(plan)
        before = self.ctx.build()
        for bad in ('', 'x' * 1000):
            with self.assertRaises(ContextError): self.ctx.apply_summary(plan, bad)
            self.assertEqual(self.ctx.build(), before)
        self.ctx.record({'role': 'assistant', 'content': 'next'})
        with self.assertRaises(ContextError): self.ctx.apply_summary(plan, 'short summary')

    def test_incomplete_and_mismatched_protocol(self):
        self.ctx.record({'role': 'assistant', 'tool_calls': [{'id': 'x'}, {'id': 'y'}]})
        self.ctx.record({'role': 'tool', 'tool_call_id': 'x', 'content': 'one'})
        with self.assertRaises(ContextError): self.ctx.build()
        self.ctx.record({'role': 'tool', 'tool_call_id': 'y', 'content': 'two'})
        self.assertEqual(len(self.ctx.build()), 5)
        self.ctx.record({'role': 'tool', 'tool_call_id': 'orphan', 'content': 'bad'})
        with self.assertRaises(ContextError): self.ctx.build()

    def test_budget_tools_calibration_and_floor(self):
        estimate = self.ctx.assess([]).tokens
        tools = [{'type': 'function', 'function': {'description': 'x' * 5000}}]
        actual = self.ctx.assess(tools)
        self.assertGreater(actual.tokens, estimate)
        self.assertEqual(actual.status, ContextStatus.TARGET_UNREACHABLE)
        self.assertEqual(self.ctx.mask(tools), 0)
        raw = self.ctx.budget.raw_request(self.ctx.build(), tools)
        self.ctx.observe_usage(raw, raw * 2)
        self.assertGreaterEqual(self.ctx.assess(tools).tokens, raw * 2)
        self.assertEqual(ContextConfig().trigger, 54400)
        self.assertEqual(ContextConfig().target, 38400)
        self.assertLess(ContextConfig(hard_input_budget=1000).trigger, 1000)
        with self.assertRaises(ValueError): ContextConfig(compact_target=.9)

    def test_hard_overflow_and_archive_limit(self):
        ctx = ContextManager(HistoryStore(self.path), ContextConfig(hard_input_budget=40))
        ctx.initialize({'role':'system','content':'s'*500}, {'role':'user','content':'t'})
        self.assertEqual(ctx.assess([]).status, ContextStatus.OVERFLOW)
        store = HistoryStore(self.path, max_bytes=120)
        store.initialize()
        rid = store.append({'role':'user','content':'ok'})
        old = self.path.read_bytes()
        with self.assertRaises(HistoryError): store.append({'content':'x'*1000})
        self.assertEqual(self.path.read_bytes(), old)
        self.assertEqual(store.read(rid)['content'], 'ok')

    def test_raw_and_active_separate_for_normalization(self):
        raw = {'role':'assistant','content':'raw'}
        rid = self.ctx.record(raw, active_message={'role':'assistant','content':'view'})
        self.assertEqual(self.ctx.read_history(rid), raw)
        self.assertEqual(self.ctx.build()[-1]['content'], 'view')
