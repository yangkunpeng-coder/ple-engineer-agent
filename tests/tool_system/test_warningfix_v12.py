"""Targeted regressions based on the actual WSL static audit."""
import json
import unittest
from unittest.mock import AsyncMock, Mock

import taskbridge
from tools.cad_bim.ifc_properties import _scalar
from tools.document.email_reader import _read
from tool_system.types import ToolResult


class WarningFixV12Tests(unittest.IsolatedAsyncioTestCase):
    async def test_relay_rejects_non_string_fields_before_dispatch(self) -> None:
        session = Mock(spec=taskbridge.Session)
        session.exec = AsyncMock(return_value={'ok': True})
        session.read_result = AsyncMock(return_value={'ok': True})
        session.write_file = AsyncMock(return_value=0)
        relay = taskbridge.Relay(session)
        for route, fields in [('exec', {}), ('exec', {'command': 7}),
                              ('read_file', {'path': None}),
                              ('write_file', {'path': [], 'content_b64': ''})]:
            with self.subTest(route=route, fields=fields):
                status, _, body = await relay._route('POST', f'/{relay.token}/{route}', '', {}, json.dumps(fields).encode())
                self.assertEqual(status, 200)
                self.assertFalse(json.loads(body)['ok'])
        session.exec.assert_not_awaited()
        session.read_result.assert_not_awaited()
        session.write_file.assert_not_awaited()
        status, _, body = await relay._route('POST', f'/{relay.token}/exec', '', {}, b'{"command":"echo ok"}')
        self.assertEqual(status, 200)
        self.assertTrue(json.loads(body)['ok'])
        session.exec.assert_awaited_once_with('echo ok', 120)

    async def test_relay_optional_truncation_flag(self) -> None:
        session = Mock(spec=taskbridge.Session)
        session.mcp_servers = [{'name': 'mock', 'url': 'http://mock/mcp'}]
        session.http = AsyncMock(return_value={'status': 200, 'headers': {'Content-Type': 'application/json'}, 'body': b'{}'})
        relay = taskbridge.Relay(session)
        status, _, body = await relay._mcp('POST', 'mock', '', {}, b'{}')
        self.assertEqual((status, body), (200, b'{}'))
        session.http.return_value['truncated'] = True
        status, _, _ = await relay._mcp('POST', 'mock', '', {}, b'{}')
        self.assertEqual(status, 502)

    def test_mime_report_preserves_nullable_pagination(self) -> None:
        raw = b'Subject: Type audit\r\nContent-Type: text/plain; charset=utf-8\r\n\r\nabcdef'
        result = _read(raw, 0, 3)
        self.assertNotIsInstance(result, ToolResult)
        assert not isinstance(result, ToolResult)
        self.assertEqual((result['body'], result['next_body_offset']), ('abc', 3))
        tail = _read(raw, 3, 3)
        assert not isinstance(tail, ToolResult)
        self.assertEqual((tail['body'], tail['next_body_offset']), ('def', None))

    def test_ifc_scalar_types_remain_distinct(self) -> None:
        for raw, expected in [('IFCBOOLEAN(.T.)', True), ('IFCREAL(1.25)', 1.25), ('IFCLABEL(\'example\')', 'example')]:
            with self.subTest(raw=raw):
                self.assertEqual(_scalar(raw)['value'], expected)
