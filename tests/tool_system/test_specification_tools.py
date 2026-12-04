"""Independent fixtures; no task grader or reference solutions are used."""
from support import SessionStub
import hashlib
import io
import json
import math
import unittest

from docx import Document
from openpyxl import load_workbook
from tool_system.executor import ToolExecutor
from tool_system.loader import load_python_tools
from tool_system.registry import ToolRegistry
from tool_system.types import ToolContext
from tools.bootstrap import TOOL_MODULES

SEC = '''<?xml version="1.0" encoding="windows-1252"?>
<SEC><HDR>Guide header</HDR><SCN>SECTION 01 00 00</SCN><STL>TEST SECTION</STL><DTE>01/26</DTE>
<NTE><NPR>Designer’s note; do not deliver.</NPR></NTE>
<PRT><TTL>PART 1 GENERAL</TTL><SPT><TTL>REFERENCES</TTL><REF><ORG>Example</ORG><RID>EX 1</RID><RTL>(2025) Title</RTL></REF>
<TXT>Retain this original paragraph.</TXT><SPT><TTL>Nested heading</TTL><TXT>Use [red][blue] material.</TXT></SPT></SPT></PRT>
<PRT><TTL>PART 2 PRODUCTS</TTL><SPT><TTL>MATERIALS</TTL>[<TXT>Alternative A</TXT>][<TXT>Alternative B</TXT>]<TXT>Provide <MET>25 mm</MET> <ENG>1 inch</ENG>.</TXT></SPT></PRT>
<PRT><TTL>PART 3 EXECUTION</TTL><SPT><TTL>INSTALLATION</TTL><TXT>Install as indicated.</TXT><OLG><OLI>First item.</OLI><OLI>Second item.</OLI></OLG></SPT></PRT><END/></SEC>'''.encode('cp1252')
IFC = b"""ISO-10303-21; HEADER; FILE_SCHEMA(('IFC4')); ENDSEC; DATA;
#1=IFCTEXT('O''Brien; #99'); /* comment ; #42 */
#2 = IFCSPACE('name',
 #1,$,(#1,#3));
#3=IFCLOCALPLACEMENT($,#2); ENDSEC; END-ISO-10303-21;"""
IES = b"""IESNA:LM-63-2002
TILT=NONE
1 1000 2 2 1 1 1 1 1 1
1 1 10
0 90
0
50 50
"""


class FakeSession(SessionStub):
    def __init__(self) -> None:
        self.files={'guide.sec':SEC,'model.ifc':IFC,'fixture.ies':IES}
    async def read_file(self, path: str, /) -> bytes:
        return self.files[path]
    async def write_file(self, path: str, data: bytes | str, /) -> int:
        self.files[path]=data.encode() if isinstance(data, str) else data
        return len(self.files[path])
    async def log(self, text: str, /) -> None:
        pass


class SpecificationToolsTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self) -> None:
        self.session=FakeSession()
        registry=ToolRegistry()
        load_python_tools(registry,TOOL_MODULES)
        self.executor=ToolExecutor(registry,ToolContext(self.session))

    async def call(self,name,**args):
        result=await self.executor.execute(name,args)
        self.assertTrue(result.ok,result.content)
        return json.loads(result.content)

    async def reject(self,name,**args):
        result=await self.executor.execute(name,args)
        self.assertFalse(result.ok,result.content)
        return result.content

    async def test_sec_numbering_choices_and_filters(self) -> None:
        result=await self.call('read_spec_guide',path='guide.sec',block_count=100)
        self.assertEqual(result['source_sha256'],hashlib.sha256(SEC).hexdigest())
        texts=[b['text'] for b in result['blocks']]
        self.assertIn('1.1 REFERENCES',texts)
        self.assertIn('1.1.1 Nested heading',texts)
        self.assertIn('a. First item.',texts)
        self.assertIn('[',texts)
        self.assertIn('][',texts)
        self.assertIn('Provide [MET: 25 mm] [ENG: 1 inch].',texts)
        self.assertTrue(any('Designer’s note' in t for t in texts))
        paged=await self.call('read_spec_guide',path='guide.sec',kinds=['article'],block_count=1)
        self.assertEqual(paged['matching_count'],4)
        second=await self.call('read_spec_guide',path='guide.sec',kinds=['article'],start_block=paged['next_block'])
        self.assertEqual(second['blocks'][0]['text'],'1.1.1 Nested heading')
        choice=await self.call('read_spec_guide',path='guide.sec',section_prefix='2',only_choices=True)
        self.assertTrue(all(b['section'].startswith('2.') for b in choice['blocks']))

    async def test_sec_tailoring_preserves_and_rejects_unresolved(self) -> None:
        guide=await self.call('read_spec_guide',path='guide.sec',block_count=100)
        blocks=guide['blocks']; base={'source_path':'guide.sec','path':'spec.docx','source_sha256':guide['source_sha256']}
        self.session.files['spec.docx']=b'old'
        await self.reject('write_spec_docx',**base,edits=[])
        self.assertEqual(self.session.files['spec.docx'],b'old')
        draft=await self.call('write_spec_docx',**base,edits=[],allow_unresolved=True)
        self.assertGreater(draft['unresolved_count'],0)
        text=[p.text for p in Document(io.BytesIO(self.session.files['spec.docx'])).paragraphs]
        self.assertFalse(any('Designer' in t for t in text))
        self.assertIn('Retain this original paragraph.',text)
        self.assertIn('a. First item.',text)
        a=next(b['id'] for b in blocks if 'Use [red]' in b['text'])
        start=next(b['id'] for b in blocks if b['section']=='2.1' and b['text']=='[')
        end=next(b['id'] for b in blocks if b['text'].startswith('Provide [MET:'))
        edits=[{'start_block':a,'end_block':a,'paragraphs':['Use red material.']},
               {'start_block':start,'end_block':end,'paragraphs':['Alternative A','Provide 1 inch.']}]
        self.session.files['edits.json']=json.dumps(edits).encode()
        final=await self.call('write_spec_docx',**base,edits=[],edits_path='edits.json')
        self.assertEqual(final['unresolved_count'],0)
        text=[p.text for p in Document(io.BytesIO(self.session.files['spec.docx'])).paragraphs]
        self.assertIn('Retain this original paragraph.',text)
        self.assertNotIn('Alternative B',text)
        self.assertEqual(text[-1],'-- End of Section --')
        before=self.session.files['spec.docx']
        await self.reject('write_spec_docx',**{**base,'source_sha256':'bad'},edits=edits)
        await self.reject('write_spec_docx',**base,edits=[edits[0],edits[0]])
        self.assertEqual(self.session.files['spec.docx'],before)

    async def test_sec_long_block_continuation_and_empty_part(self) -> None:
        long=SEC.replace(b'Retain this original paragraph.',b'"'*9000)
        self.session.files['long.sec']=long
        first=await self.call('read_spec_guide',path='long.sec',query='"""',max_chars_per_block=8000)
        self.assertGreater(first['next_text_offset'],0)
        second=await self.call('read_spec_guide',path='long.sec',query='"""',start_block=first['next_block'],text_offset=first['next_text_offset'],max_chars_per_block=8000)
        self.assertEqual(len(first['blocks'][0]['text'])+len(second['blocks'][0]['text']),9000)
        guide=await self.call('read_spec_guide',path='guide.sec',block_count=100)
        part3=next(b['id'] for b in guide['blocks'] if b['kind']=='part' and b['section']=='3')
        end=guide['block_count']-1
        await self.call('write_spec_docx',source_path='guide.sec',path='empty.docx',source_sha256=guide['source_sha256'],edits=[{'start_block':part3+1,'end_block':end,'paragraphs':[]}],allow_unresolved=True)
        text=[p.text for p in Document(io.BytesIO(self.session.files['empty.docx'])).paragraphs]
        self.assertEqual(text[-3:],['PART 3 EXECUTION','Not used.','-- End of Section --'])

    async def test_workbook_append_replace_and_literal_values(self) -> None:
        path='book.xlsx'
        await self.call('write_xlsx_table',path=path,sheet='Feeders',columns=['tag','volts'],rows=[['=1+1',480]])
        await self.call('write_xlsx_table',path=path,base_path=path,mode='append',sheet='Feeders',columns=['tag','volts'],rows=[['B',208]])
        await self.call('write_xlsx_table',path=path,base_path=path,mode='append',sheet='Register',columns=['id'],rows=[['001']])
        before=self.session.files[path]
        await self.reject('write_xlsx_table',path=path,base_path=path,mode='append',sheet='Feeders',columns=['bad'],rows=[['X']])
        await self.reject('write_xlsx_table',path=path,base_path=path,mode='append',sheet='feeders',columns=['tag','volts'],rows=[])
        self.assertEqual(before,self.session.files[path])
        wb=load_workbook(io.BytesIO(before));self.assertEqual(wb.sheetnames,['Feeders','Register'])
        self.assertEqual(wb['Feeders']['A2'].data_type,'s')
        self.assertEqual(wb['Feeders']['A2'].value,'=1+1')
        self.assertEqual(wb['Feeders']['B3'].value,208)
        self.assertEqual(wb['Register']['A2'].value,'001');wb.close()
        await self.call('write_xlsx_table',path=path,base_path=path,mode='replace',sheet='Feeders',columns=['tag','volts'],rows=[['C',120]])
        wb=load_workbook(io.BytesIO(self.session.files[path]));self.assertEqual(wb['Feeders'].max_row,2);self.assertEqual(wb['Register']['A2'].value,'001');wb.close()

    async def test_ifc_query_strings_references_and_pagination(self) -> None:
        result=await self.call('query_ifc_entities',path='model.ifc',max_entities=1)
        self.assertEqual(result['entity_count'],3)
        self.assertEqual(result['entities'][0]['references'],[])
        self.assertEqual(result['next_after_id'],1)
        result=await self.call('query_ifc_entities',path='model.ifc',entity_types=['ifcspace'])
        self.assertEqual(result['entities'][0]['references'],[1,3])
        result=await self.call('query_ifc_entities',path='model.ifc',entity_ids=[3,99])
        self.assertEqual(result['missing_ids'],[99]);self.assertEqual(result['entities'][0]['id'],3)

    async def test_room_photometry_independent_numeric_example(self) -> None:
        args=dict(ies_path='fixture.ies',width_ft=2,depth_ft=2,ceiling_height_ft=3,workplane_height_ft=.5,
                  fixtures=[{'x_ft':1,'y_ft':1,'mounting_height_ft':2.5}],reflectance={'floor':0,'wall':0,'ceiling':0},
                  light_loss_factor=.8,input_watts=10,grid_spacing_ft=1,grid_offset_ft=1)
        result=await self.call('calculate_room_photometry',**args)
        self.assertEqual(result['grid_points'],1)
        self.assertAlmostEqual(result['luminaire_flux_lm'],200*math.pi)
        self.assertAlmostEqual(result['avg_maintained_fc'],20)
        self.assertAlmostEqual(result['min_fc'],20)
        self.assertAlmostEqual(result['uniformity_avg_to_min'],1)
        self.assertAlmostEqual(result['lpd_w_ft2'],2.5)
        refl=await self.call('calculate_room_photometry',**{**args,'reflectance':{'floor':.5,'wall':.5,'ceiling':.5}})
        self.assertAlmostEqual(refl['indirect_fc'],(200*math.pi*.8-20*4)/32)
        await self.reject('calculate_room_photometry',**{**args,'grid_offset_ft':0,'max_evaluations':1})
        self.session.files['bad.ies']=IES.replace(b'TILT=NONE',b'TILT=INCLUDE')
        await self.reject('calculate_room_photometry',**{**args,'ies_path':'bad.ies'})

    async def test_feeder_fill_voltage_drop_and_raceway_correction(self) -> None:
        args=dict(voltage_v=480,design_current_a=100,length_ft=100,power_factor=1,
                  conductors=[dict(size='A',ampacity_a=60,resistance_ohm_per_kft=.2,reactance_ohm_per_kft=.1,area_in2=.1,other_conductor_area_in2=.05)],
                  raceways=[{'size':'1','interior_area_in2':1},{'size':'2','interior_area_in2':2}],installed_raceway='1',available_raceways=2,
                  full_size_conductors_per_set=4,max_voltage_drop_pct=3,max_fill_pct=40)
        r=await self.call('evaluate_feeder_options',**args)
        self.assertFalse(r['installed_raceway_feasible']);self.assertEqual(r['required_raceway'],'2')
        selected=r['candidates'][0];self.assertEqual(selected['sets'],2)
        self.assertAlmostEqual(selected['vd_v'],math.sqrt(3));self.assertAlmostEqual(selected['fill_pct'],22.5)
        r=await self.call('evaluate_feeder_options',**{**args,'available_raceways':1});self.assertEqual(r['status'],'no_feasible_selection')

    async def test_radial_faults_voltage_referral_and_motor_propagation(self) -> None:
        buses=[dict(id='source',voltage_v=480,ratings_ka=[10,20]),dict(id='child',voltage_v=480,ratings_ka=[10,20],motor_fla_a=100),dict(id='low',voltage_v=240,ratings_ka=[10,20],motor_fla_a=20)]
        branches=[dict(upstream='source',downstream='child',resistance_ohm=.01,reactance_ohm=0),dict(upstream='child',downstream='low',resistance_ohm=.01,reactance_ohm=0)]
        args=dict(source_bus='source',source_fault_mva=10,source_x_over_r=0,buses=buses,branches=branches,motor_multiplier=4)
        r=await self.call('calculate_radial_faults',**args);source,child,low=r['buses']
        self.assertAlmostEqual(source['source_fault_ka'],10e6/(math.sqrt(3)*480)/1000)
        self.assertAlmostEqual(source['motor_ka'],.4);self.assertAlmostEqual(child['motor_ka'],.4);self.assertAlmostEqual(low['motor_ka'],.08)
        self.assertAlmostEqual(low['r_ohm'],(.02304+.01)/4+.01)
        self.assertEqual(source['specified_rating_ka'],20)
        await self.reject('calculate_radial_faults',**{**args,'branches':[dict(upstream='low',downstream='child',resistance_ohm=.01,reactance_ohm=0),branches[1]]})

    async def test_generator_sequence_formula_and_constraints(self) -> None:
        args=dict(rated_kva=100,rated_kw=80,rated_power_factor=.8,subtransient_reactance_pu=.1,
                  loads=[dict(id='emergency',running_kva=10,starting_kva=20,first_step_required=True),dict(id='optional',running_kva=20,starting_kva=50)],
                  steps=[['emergency'],['optional']],recovery_intercept_s=.5,recovery_s_per_pct=.1,max_dip_pct=10,max_recovery_s=3)
        r=await self.call('check_generator_steps',**args);self.assertTrue(r['ok'])
        self.assertAlmostEqual(r['steps'][0]['voltage_dip_pct'],200/102)
        self.assertAlmostEqual(r['steps'][1]['voltage_dip_pct'],500/106)
        self.assertAlmostEqual(r['steps'][1]['recovery_s'],.5+.1*500/106)
        self.assertEqual(r['final_running_kw'],24)
        r=await self.call('check_generator_steps',**{**args,'steps':[['optional'],['emergency']]});self.assertFalse(r['ok'])
        await self.reject('check_generator_steps',**{**args,'steps':[['emergency'],['emergency']]})
