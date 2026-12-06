"""Exercise absolute budgets and bounded I/O with fake clocks and transports."""
import asyncio
from types import SimpleNamespace
import unittest
from unittest.mock import AsyncMock, Mock, patch

import taskbridge
from runtime_deadline import Deadline, DeadlineExceeded, OperationTimeout


class DeadlineTests(unittest.IsolatedAsyncioTestCase):
    async def test_reserve_and_phase_cap_are_each_applied_once(self):
        clock = SimpleNamespace(now=100.)
        with patch("runtime_deadline.monotonic", lambda: clock.now):
            task = Deadline.after(40)
            phase = task.limit(reserve=15, cap=30)
            self.assertEqual(phase.remaining(), 25)
            call = phase.limit(reserve=5)
            self.assertEqual(call.remaining(), 20)
            clock.now += 19.25
            with self.assertRaises(DeadlineExceeded):
                call.wire_timeout(120)
            clock.now += 1
            callback = AsyncMock()
            with self.assertRaises(DeadlineExceeded):
                await call.wait(callback)
            callback.assert_not_called()

    async def test_local_timeout_does_not_swallow_task_cancellation(self):
        with self.assertRaises(OperationTimeout) as timed_out:
            await Deadline.after(.01).wait(lambda: asyncio.sleep(60), outcome_unknown=True)
        self.assertTrue(timed_out.exception.outcome_unknown)
        with self.assertRaises(asyncio.CancelledError):
            await Deadline.after(10).wait(AsyncMock(side_effect=asyncio.CancelledError))

    async def test_exec_uses_remaining_wire_budget(self):
        session = taskbridge.Session(Mock(), {"instruction": "test"})
        session.request = AsyncMock(return_value={"exit_code": 0, "output": ""})
        clock = SimpleNamespace(now=10.)
        with patch("runtime_deadline.monotonic", lambda: clock.now):
            deadline = Deadline.after(6)
            clock.now += 2.5
            await session.exec("pwd", deadline=deadline)
        session.request.assert_awaited_once_with("exec", command="pwd", timeout_sec=3)

    async def test_chunked_write_rechecks_budget_and_reports_partial_outcome(self):
        clock = SimpleNamespace(now=10.)
        session = taskbridge.Session(Mock(), {"instruction": "test"})

        async def first_chunk(*args, **kwargs):
            clock.now += 5
            return {"ok": True, "size": 4}

        session.request = AsyncMock(side_effect=first_chunk)
        with patch("runtime_deadline.monotonic", lambda: clock.now), patch.object(taskbridge, "WRITE_CHUNK", 4):
            with self.assertRaises(OperationTimeout) as partial:
                await session.write_file("out.txt", b"12345678", deadline=Deadline.after(4))
        self.assertTrue(partial.exception.outcome_unknown)
        self.assertEqual(session.request.await_count, 1)

    async def test_mcp_timeout_is_recomputed_per_page(self):
        import json
        clock = SimpleNamespace(now=100., timeouts=[])

        class Transport:
            async def http(self, url, method, headers, body, *, timeout_sec):
                request = json.loads(body)
                clock.timeouts.append(timeout_sec)
                clock.now += 1
                result = {"tools": []}
                if len(clock.timeouts) == 1:
                    result["nextCursor"] = "next"
                body = json.dumps({"jsonrpc": "2.0", "id": request["id"], "result": result}).encode()
                return {"status": 200, "headers": {}, "body": body}

        with patch("runtime_deadline.monotonic", lambda: clock.now):
            await taskbridge.MCPClient(Transport(), "http://mock/mcp").list_tools(deadline=Deadline.after(3.5))
        self.assertEqual(clock.timeouts, [3, 2])
