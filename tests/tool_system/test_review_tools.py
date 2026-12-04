"""Synthetic, independently checked document review and bounded planning cases."""
from support import SessionStub
import io
import json
import unittest
from decimal import Decimal
from itertools import product

from pypdf import PdfWriter
from pypdf.generic import (ArrayObject, DecodedStreamObject, DictionaryObject,
                           FloatObject, NameObject, NumberObject, TextStringObject)
from pypdf.annotations import Rectangle
from tool_system.executor import ToolExecutor
from tool_system.loader import load_python_tools
from tool_system.registry import ToolRegistry
from tool_system.types import ToolContext


def fixture():
    w=PdfWriter(); p=w.add_blank_page(width=612,height=792)
    font=DictionaryObject({NameObject('/Type'):NameObject('/Font'),NameObject('/Subtype'):NameObject('/Type1'),NameObject('/BaseFont'):NameObject('/Helvetica')})
    p[NameObject('/Resources')]=DictionaryObject({NameObject('/Font'):DictionaryObject({NameObject('/F1'):font})})
    stream=DecodedStreamObject();stream.set_data(b'BT /F1 12 Tf 72 500 Td (S-501) Tj ET BT /F1 9 Tf 200 300 Td (OTHER) Tj ET')
    p[NameObject('/Contents')]=w._add_object(stream)
    p[NameObject('/UserUnit')]=FloatObject(2)
    a=Rectangle(rect=(72,100,144,172))
    for k,v in {'/NM':'r1','/T':'Reviewer','/Contents':'Revise anchor','/CreationDate':'D:20260101000000Z','/Subj':'Change'}.items():
        a[NameObject(k)]=TextStringObject(v)
    a[NameObject('/C')]=ArrayObject([FloatObject(.1),FloatObject(.2),FloatObject(.3)])
    a[NameObject('/OC')]=w._add_object(DictionaryObject({NameObject('/Type'):NameObject('/OCG'),NameObject('/Name'):TextStringObject('Review')}))
    w.add_annotation(0,a)
    pop=DictionaryObject({NameObject('/Type'):NameObject('/Annot'),NameObject('/Subtype'):NameObject('/Popup'),NameObject('/Rect'):ArrayObject([NumberObject(0),NumberObject(0),NumberObject(10),NumberObject(10)])})
    w.add_annotation(0,pop)
    b=io.BytesIO();w.write(b);return b.getvalue()


class Session(SessionStub):
    def __init__(self) -> None:
        self.files={'a.pdf':fixture(),'a.xml':b'<root xmlns="urn:test"><comment id="1"><value>A</value><value>B</value><empty/></comment><comment id="2"><value>Other</value></comment></root>',
                    'bad.xml':b'<!DOCTYPE r [<!ENTITY e SYSTEM "file:///etc/passwd">]><r>&e;</r>'}
    async def log(self, text: str, /) -> None:pass
    async def read_file(self, path: str, /) -> bytes:return self.files[path]


class ReviewTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self) -> None:
        r=ToolRegistry();load_python_tools(r,('tools.document.pdf_review','tools.data.xml_tools','tools.verification.dependencies','tools.optimization.bundling','tools.engineering.issue_cost'))
        self.session=Session();self.executor=ToolExecutor(r,ToolContext(self.session))

    async def call(self, name, **kw):
        result=await self.executor.execute(name,kw);self.assertTrue(result.ok,result.content);self.assertLess(len(result.content),20000);return json.loads(result.content)

    async def reject(self,name,**kw):
        self.assertFalse((await self.executor.execute(name,kw)).ok)

    async def test_annotations_area_metadata_and_paging(self) -> None:
        out=await self.call('read_pdf_annotations',path='a.pdf')
        self.assertEqual(out['total_records'],1);a=out['records'][0]
        self.assertEqual((a['id'],a['author'],a['layer_name'],a['contents']),('r1','Reviewer','Review','Revise anchor'))
        self.assertAlmostEqual(a['rect_area_square_inches'],4)
        self.assertEqual(a['color'],[.1,.2,.3]);self.assertEqual(out['user_unit'],2)
        out=await self.call('read_pdf_annotations',path='a.pdf',include_popups=True,limit=1)
        self.assertEqual(out['next_offset'],1)
        out=await self.call('read_pdf_annotations',path='a.pdf',include_popups=True,offset=1)
        self.assertEqual(out['records'][0]['subtype'],'/Popup');self.assertIsNone(out['next_offset'])
        await self.reject('read_pdf_annotations',path='a.pdf',page_number=2)

    async def test_text_origin_filter_and_invalid_bounds(self) -> None:
        out=await self.call('read_pdf_text_positions',path='a.pdf',query='s-501')
        self.assertEqual(out['records'][0]['origin'],[72,500]);self.assertEqual(out['total_records'],1)
        out=await self.call('read_pdf_text_positions',path='a.pdf',region=[190,290,210,310])
        self.assertEqual(out['records'][0]['text'],'OTHER')
        await self.reject('read_pdf_text_positions',path='a.pdf',region=[10,0,0,5])

    async def test_xml_namespaces_repeated_values_and_unsafe_declarations(self) -> None:
        out=await self.call('read_xml_records',path='a.xml',tag='comment',limit=1)
        self.assertEqual(out['total_records'],2);self.assertEqual(out['next_offset'],1)
        row=out['records'][0];self.assertEqual(row['attributes']['id']['text'],'1')
        self.assertEqual([c['text'] for c in row['children']],['A','B',''])
        out=await self.call('read_xml_records',path='a.xml',tag='{urn:test}comment',offset=1)
        self.assertEqual(out['records'][0]['attributes']['id']['text'],'2');self.assertIsNone(out['next_offset'])
        await self.reject('read_xml_records',path='bad.xml',tag='r')

    async def test_dependency_reverse_closure_cycles_and_direction(self) -> None:
        refs=[dict(dependent=a,target=b) for a,b in [('B','A'),('C','B'),('B','C'),('A','D')]]
        kwargs=dict(objects=['A','B','C','D','E'],references=refs,changed=['A'])
        out=await self.call('trace_dependency_impact',**kwargs,limit=2)
        self.assertEqual(out['impacted_count'],3);self.assertEqual(out['transitive_count'],2);self.assertEqual(out['next_offset'],2)
        out=await self.call('trace_dependency_impact',**kwargs,offset=2)
        self.assertEqual(out['records'],[dict(object='C',because_target_changed='B',root='A',depth=2)])
        await self.reject('trace_dependency_impact',**dict(kwargs,references=[dict(dependent='B',target='UNKNOWN')]))

    async def test_pack_optimum_budget_and_infeasible(self) -> None:
        groups=[dict(group_id=str(i),size=s,count=1) for i,s in enumerate([6,5,3,2,2,2])]
        low=await self.call('pack_indivisible_groups',groups=groups,capacity=10,node_budget=1)
        self.assertEqual(low['status'],'budget_exhausted');self.assertFalse(low['optimal']);self.assertEqual(low['bundle_count'],3)
        out=await self.call('pack_indivisible_groups',groups=groups,capacity=10)
        self.assertTrue(out['optimal']);self.assertEqual(out['bundle_count'],2)
        self.assertEqual(sorted(g for b in out['bundles'] for g in b['groups']),sorted(x['group_id'] for x in groups))
        self.assertTrue(all(b['size']<=10 for b in out['bundles']))
        out=await self.call('pack_indivisible_groups',groups=groups,capacity=10,count_capacity=2)
        self.assertEqual(out['bundle_count'],3);self.assertTrue(all(b['count']<=2 for b in out['bundles']))
        out=await self.call('pack_indivisible_groups',groups=groups,capacity=5)
        self.assertEqual(out['status'],'infeasible');self.assertEqual(out['oversized_groups'],['0'])

    async def test_packing_matches_small_exhaustive_reference(self) -> None:
        cases=[([4,4,4,3,3,2],[2,1,2,1,2,1],8,3),([6,5,3,2,2,2],[1]*6,10,6),([0,0,2,2,2],[3,2,1,2,2],4,4)]
        for sizes,counts,cap,count_cap in cases:
            n=len(sizes); optimum=n
            for assignment in product(range(n),repeat=n):
                used=set(assignment)
                if len(used)>=optimum:continue
                if all(sum(sizes[i] for i in range(n) if assignment[i]==j)<=cap and sum(counts[i] for i in range(n) if assignment[i]==j)<=count_cap for j in used):optimum=len(used)
            result=await self.call('pack_indivisible_groups',groups=[dict(group_id=str(i),size=s,count=c) for i,(s,c) in enumerate(zip(sizes,counts, strict=True))],capacity=cap,count_capacity=count_cap)
            self.assertEqual(result['bundle_count'],optimum);self.assertTrue(result['optimal'])

    async def test_issue_cost_calendar_and_exact_decimal(self) -> None:
        rates=dict(per_bundle='10',per_sheet='2',per_markup_area='1.25',per_added_sheet='8',per_marked_sheet='3',per_overflow_sheet='4',per_nonconcurrence='5',delay_linear='6',delay_quadratic='2',sheets_per_day=2,days_per_bundle=1,days_per_nonconcurrence=1)
        kw=dict(rates=rates,production_start='2026-01-01',deadline='2026-01-04',start_is_day_one=True,produced_sheets=5,reissued_sheets=4,added_sheets=1,bundles=2,markup_area='2.4',marked_sheets=3,overflow_sheets=1,nonconcurrences=1)
        out=await self.call('calculate_issue_cost',**kw)
        self.assertEqual((out['production_days'],out['finish_date'],out['delay_days']),(6,'2026-01-06',2))
        self.assertEqual(Decimal(out['ledger']['markup_incorporation']),3)
        self.assertEqual(Decimal(out['ledger']['delay']),20)
        self.assertEqual(Decimal(out['total']),77)
        out=await self.call('calculate_issue_cost',**dict(kw,start_is_day_one=False))
        self.assertEqual(out['delay_days'],3)
        await self.reject('calculate_issue_cost',**dict(kw,overflow_sheets=4))
