"""Document library tests using synthetic files and a TaskBridge-shaped session."""
from support import SessionStub
from support import active_sheet
import io
import json
import unittest
from datetime import datetime

from docx import Document
from openpyxl import Workbook
from pypdf import PdfWriter
from pypdf.generic import (DecodedStreamObject, DictionaryObject, NameObject)

from tool_system.executor import ToolExecutor
from tool_system.loader import load_python_tools
from tool_system.registry import ToolRegistry
from tool_system.types import ToolContext
from tools.bootstrap import TOOL_MODULES


def pdf_fixture():
    writer = PdfWriter()
    page = writer.add_blank_page(width=612, height=792)
    font = DictionaryObject({NameObject('/Type'): NameObject('/Font'), NameObject('/Subtype'): NameObject('/Type1'),
                             NameObject('/BaseFont'): NameObject('/Helvetica')})
    page[NameObject('/Resources')] = DictionaryObject({NameObject('/Font'): DictionaryObject({NameObject('/F1'): font})})
    content = DecodedStreamObject()
    content.set_data(b'BT /F1 12 Tf 50 700 Td (Safety CHECK check requirements.) Tj ET')
    page[NameObject('/Contents')] = writer._add_object(content)
    writer.add_blank_page(width=612, height=792)
    buf = io.BytesIO()
    writer.write(buf)
    return buf.getvalue()


def xlsx_fixture():
    wb = Workbook()
    ws = active_sheet(wb)
    ws.title = 'Records'
    ws.append(['Item', 'Value', 'Date', 'Formula'])
    ws.append(['A', 42, datetime(2025, 7, 14), '=B2*2'])
    ws.append(['long' * 100, 2, None, None])
    wb.create_sheet('Second').sheet_state = 'hidden'
    buf = io.BytesIO()
    wb.save(buf)
    return buf.getvalue()


class FakeSession(SessionStub):
    def __init__(self) -> None:
        self.files = {'/task/sample.pdf': pdf_fixture(), '/task/sample.xlsx': xlsx_fixture()}
        self.logs = []
    async def read_file(self, path: str, /) -> bytes:
        return self.files[path]
    async def write_file(self, path: str, content: bytes | str, /) -> int:
        assert isinstance(content, bytes)
        self.files[path] = content
        return len(content)
    async def log(self, text: str, /) -> None:
        self.logs.append(text)


class DocumentToolTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self) -> None:
        self.session = FakeSession()
        registry = ToolRegistry()
        load_python_tools(registry, TOOL_MODULES)
        self.executor = ToolExecutor(registry, ToolContext(self.session))

    async def call(self, name, **args):
        result = await self.executor.execute(name, args)
        self.assertTrue(result.ok, result.content)
        return json.loads(result.content)

    async def test_pdf_pages_and_textless_page(self) -> None:
        out = await self.call('read_pdf_pages', path='/task/sample.pdf', page_count=1)
        self.assertEqual(out['page_count'], 2)
        self.assertIn('Safety CHECK', out['pages'][0]['text'])
        self.assertEqual(out['next_page'], 2)
        blank = await self.call('read_pdf_pages', path='/task/sample.pdf', start_page=2)
        self.assertTrue(blank['pages'][0]['no_text_layer_detected'])
        self.assertIsNone(blank['next_page'])
        self.assertFalse((await self.executor.execute('read_pdf_pages', {'path': '/task/sample.pdf', 'start_page': 3})).ok)

    async def test_pdf_search_and_continuation(self) -> None:
        first = await self.call('search_pdf_text', path='/task/sample.pdf', queries=['check'], max_hits=1)
        self.assertEqual(len(first['hits']), 1)
        self.assertEqual(first['next_page'], 1)
        self.assertEqual(first['next_match_offset'], 1)
        second = await self.call('search_pdf_text', path='/task/sample.pdf', queries=['check'],
                                 start_page=first['next_page'], match_offset=first['next_match_offset'])
        self.assertEqual(len(second['hits']), 1)
        self.assertGreater(second['hits'][0]['offset'], first['hits'][0]['offset'])
        self.assertEqual(second['pages_without_text'], [2])

    async def test_excel_metadata_and_range(self) -> None:
        path = '/task/sample.xlsx'
        info = await self.call('inspect_excel', path=path, max_sheets=1)
        self.assertEqual(info['sheet_count'], 2)
        self.assertEqual(info['sheets'][0]['name'], 'Records')
        self.assertEqual(info['next_sheet'], 2)
        other = await self.call('inspect_excel', path=path, start_sheet=2)
        self.assertEqual(other['sheets'][0]['state'], 'hidden')
        rows = await self.call('read_excel_range', path=path, sheet='Records', start_row=2, row_count=1, column_count=4)
        self.assertEqual(rows['columns'], ['A','B','C','D'])
        self.assertEqual(rows['rows'][0]['values'], ['A',42,'2025-07-14T00:00:00',None])
        self.assertEqual(rows['next_row'], 3)
        formulas = await self.call('read_excel_range', path=path, sheet='Records', start_row=2, row_count=2,
                                   column_count=4, mode='formula', max_cell_chars=20)
        self.assertEqual(formulas['rows'][0]['values'][3], '=B2*2')
        self.assertEqual(formulas['truncated_cells'], ['A3'])
        self.assertIsNone(formulas['next_row'])
        self.assertFalse((await self.executor.execute('read_excel_range', {'path':path,'sheet':'missing'})).ok)

    async def test_word_create_read_roundtrip(self) -> None:
        path = '/task/reply.docx'
        info = await self.call('create_docx', path=path, blocks=[
            {'kind':'paragraph','text':'Dear recipient,'}, {'kind':'heading','text':'Findings'},
            {'kind':'table','rows':[['Item','Status'],['Example','Pending']]},
            {'kind':'bullet','text':'Action required'}])
        self.assertEqual(info['bytes_written'], len(self.session.files[path]))
        doc = Document(io.BytesIO(self.session.files[path]))
        self.assertEqual(doc.paragraphs[0].text, 'Dear recipient,')
        self.assertEqual(doc.tables[0].cell(1,1).text, 'Pending')
        out = await self.call('read_docx_blocks', path=path, block_count=3)
        self.assertEqual([b['kind'] for b in out['blocks']], ['paragraph','paragraph','table'])
        self.assertEqual(out['blocks'][2]['rows'][1], ['Example','Pending'])
        self.assertEqual(out['next_block'], 4)
        self.assertEqual((await self.call('read_docx_blocks', path=path, start_block=4))['blocks'][0]['text'], 'Action required')

    async def test_invalid_word_inputs_do_not_write(self) -> None:
        for path, blocks in [('/task/x.txt',[{'kind':'paragraph','text':'x'}]),
                             ('/task/bad.docx',[{'kind':'table','rows':[['a','b'],['c']]}]),
                             ('/task/bad.docx',[{'kind':'unknown','text':'x'}])]:
            self.assertFalse((await self.executor.execute('create_docx', {'path':path,'blocks':blocks})).ok)
            self.assertNotIn(path, self.session.files)

    async def test_output_bounds(self) -> None:
        path = '/task/long.docx'
        await self.call('create_docx', path=path, blocks=[{'kind':'paragraph','text':'a'*6000} for _ in range(5)])
        result = await self.executor.execute('read_docx_blocks', {'path':path,'max_chars_per_block':8000})
        self.assertTrue(result.ok, result.content)
        self.assertLess(len(result.content), 20000)
        self.assertEqual(json.loads(result.content)['next_block'], 3)
