"""Synthetic, task-independent compaction and template regression tests."""
from support import SessionStub
import hashlib
import io
import json
import unittest

from docx import Document
from docx.oxml import OxmlElement
from tool_system.executor import ToolExecutor
from tool_system.loader import load_python_tools
from tool_system.registry import ToolRegistry
from tool_system.types import ToolContext


class Session(SessionStub):
    def __init__(self) -> None:
        doc=Document()
        p=doc.add_paragraph();p.add_run('To:').bold=True;p.add_run(' PLACE');p.add_run('HOLDER').italic=True;p.add_run(' suffix').bold=True
        doc.add_table(rows=1,cols=1).cell(0,0).text='preserve table'
        doc.add_paragraph('Body placeholder', style='Heading 2')
        doc.sections[0].header.paragraphs[0].text='Original header'
        doc.sections[0].footer.paragraphs[0].text='Original footer'
        p=doc.add_paragraph('Field:');p.add_run()._r.append(OxmlElement('w:fldChar'))
        b=io.BytesIO();doc.save(b)
        self.files={'source.docx':b.getvalue(),'existing.docx':b'keep me'}
    async def log(self, text: str, /) -> None:pass
    async def read_file(self, path: str, /) -> bytes:return self.files[path]
    async def write_file(self, path: str, data: bytes | str, /) -> int:self.files[path]=data.encode() if isinstance(data, str) else data;return len(self.files[path])


class CompactionTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self) -> None:
        r=ToolRegistry();load_python_tools(r,('tools.engineering.compaction','tools.document.template_editor'))
        self.session=Session();self.executor=ToolExecutor(r,ToolContext(self.session))
        self.params=dict(maximum_dry_density=120, optimum_moisture_percent=10,minimum_compaction_percent=95,
                         moisture_below_optimum_pp=1,moisture_above_optimum_pp=2)
    async def call(self,name,**kwargs):
        result=await self.executor.execute(name,kwargs);self.assertTrue(result.ok,result.content);self.assertLess(len(result.content),20000);return json.loads(result.content)
    async def reject(self,name,**kwargs):
        result=await self.executor.execute(name,kwargs);self.assertFalse(result.ok,result.content)
    @staticmethod
    def point(i,d,w,reported=None):
        return dict(test_id=str(i),dry_density=d,moisture_percent=w,reported_compaction_percent=reported)
    async def test_density_and_moisture_independent_exact_boundaries(self) -> None:
        points=[self.point(1,114,9),self.point(2,114,12),self.point(3,113.999,10),self.point(4,120,12.001),self.point(5,125,8.999,104)]
        out=await self.call('check_fill_compaction',points=points,reference_correspondence='confirmed',**self.params)
        self.assertEqual((out['minimum_dry_density'],out['moisture_min_percent'],out['moisture_max_percent']),(114,9,12))
        self.assertEqual([r['numeric_pass'] for r in out['records']],[True,True,False,False,False])
        self.assertEqual((out['density_fail_count'],out['moisture_fail_count'],out['numeric_pass_count']),(1,2,2))
        self.assertEqual(out['status'],'numeric_failure');self.assertAlmostEqual(out['records'][4]['reported_minus_recomputed_pp'],104-125/120*100)
    async def test_reference_status_paging_and_invalid_points(self) -> None:
        points=[self.point(i,120,10) for i in range(60)]
        out=await self.call('check_fill_compaction',points=points,limit=10,offset=10,**self.params)
        self.assertTrue(out['all_numeric_pass']);self.assertEqual(out['status'],'conditional_reference_not_established');self.assertEqual(out['next_offset'],20);self.assertEqual(out['numeric_pass_count'],60)
        out=await self.call('check_fill_compaction',points=points[:1],reference_correspondence='mismatch',**self.params)
        self.assertEqual(out['status'],'conditional_reference_not_established')
        out=await self.call('check_fill_compaction',points=points[:1],reference_correspondence='confirmed',**self.params)
        self.assertEqual(out['status'],'numeric_pass_only')
        await self.reject('check_fill_compaction',points=[points[0],points[0]],**self.params)
        await self.reject('check_fill_compaction',points=[self.point(1,0,10)],**self.params)
    async def test_per_lift_no_pooling_and_unknown_evidence(self) -> None:
        lifts=[dict(lift_id='1',area=101,logged_test_count=2,documented_test_count=2,loose_thickness=8,roller_passes=5,prior_lift_release='confirmed'),dict(lift_id='2',area=100,logged_test_count=4,loose_thickness=13,roller_passes=7)]
        out=await self.call('check_fill_lift_coverage',lifts=lifts,area_per_test=50,minimum_tests_per_lift=3,maximum_loose_thickness=12,minimum_roller_passes=6,limit=1)
        self.assertEqual((out['total_required_tests'],out['total_logged_tests'],out['total_logged_shortfall']),(6,6,1))
        self.assertFalse(out['logged_frequency_all_pass']);self.assertFalse(out['documented_frequency_all_pass']);self.assertEqual(out['lifts_unknown_documented_count'],1)
        self.assertFalse(out['records'][0]['passes_pass']);self.assertTrue(out['records'][0]['thickness_pass'])
        out=await self.call('check_fill_lift_coverage',lifts=lifts[1:],area_per_test=50,minimum_tests_per_lift=3,maximum_loose_thickness=12)
        self.assertIsNone(out['documented_frequency_all_pass']);self.assertFalse(out['records'][0]['thickness_pass']);self.assertIsNone(out['records'][0]['passes_pass'])
        await self.reject('check_fill_lift_coverage',lifts=[lifts[0],lifts[0]],area_per_test=50,minimum_tests_per_lift=3)
    async def test_template_cross_run_replacement_and_append(self) -> None:
        source=self.session.files['source.docx'];digest=hashlib.sha256(source).hexdigest()
        edits=[dict(block=1,expected_text='To: PLACEHOLDER suffix',mode='replace',target='PLACEHOLDER',text='Recipient'),dict(block=3,expected_text='Body placeholder',mode='append',text='\nNew line')]
        out=await self.call('edit_docx_template',template_path='source.docx',output_path='out.docx',edits=edits,expected_sha256=digest)
        self.assertEqual(out['edited_blocks'],2);self.assertEqual(out['source_sha256'],digest);self.assertEqual(self.session.files['source.docx'],source)
        d=Document(io.BytesIO(self.session.files['out.docx']));self.assertEqual(d.paragraphs[0].text,'To: Recipient suffix')
        self.assertTrue(d.paragraphs[0].runs[0].bold);self.assertTrue(d.paragraphs[0].runs[-1].bold)
        style=d.paragraphs[1].style
        assert style is not None
        self.assertEqual(style.name,'Heading 2');self.assertEqual(d.paragraphs[1].text,'Body placeholder\nNew line')
        self.assertEqual(d.tables[0].cell(0,0).text,'preserve table');self.assertEqual(d.sections[0].header.paragraphs[0].text,'Original header');self.assertEqual(d.sections[0].footer.paragraphs[0].text,'Original footer')
    async def test_template_reject_stale_rich_table_and_no_partial_write(self) -> None:
        base=dict(template_path='source.docx',output_path='existing.docx')
        good=dict(block=1,expected_text='To: PLACEHOLDER suffix',mode='append',text=' x')
        for bad in [dict(block=3,expected_text='wrong',mode='replace',text='x'),dict(block=2,expected_text='preserve table',mode='replace',text='x'),dict(block=4,expected_text='Field:',mode='replace',text='x'),dict(block=1,expected_text='To: PLACEHOLDER suffix',mode='replace',target='not present',text='x')]:
            await self.reject('edit_docx_template',**base,edits=[good,bad] if bad['block']!=good['block'] else [bad]);self.assertEqual(self.session.files['existing.docx'],b'keep me')
        await self.reject('edit_docx_template',**base,edits=[good],expected_sha256='0'*64)
        await self.reject('edit_docx_template',template_path='source.docx',output_path='./source.docx',edits=[good])
        self.assertEqual(self.session.files['existing.docx'],b'keep me')
    async def test_template_full_replace_preserves_style_and_label_append(self) -> None:
        edits=[dict(block=1,expected_text='To: PLACEHOLDER suffix',mode='append',text=' new'),dict(block=3,expected_text='Body placeholder',mode='replace',text='First\nSecond')]
        await self.call('edit_docx_template',template_path='source.docx',output_path='out.docx',edits=edits)
        d=Document(io.BytesIO(self.session.files['out.docx']));self.assertTrue(d.paragraphs[0].runs[0].bold);self.assertFalse(d.paragraphs[0].runs[-1].bold)
        style=d.paragraphs[1].style
        assert style is not None
        self.assertEqual(d.paragraphs[1].text,'First\nSecond');self.assertEqual(style.name,'Heading 2')
