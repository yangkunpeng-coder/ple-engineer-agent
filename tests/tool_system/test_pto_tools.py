from support import active_sheet
from support import SessionStub, expect_dict
import asyncio
import io
import json
import unittest
from datetime import date
from typing import Literal
from openpyxl import Workbook
from tool_system.types import ToolContext, ToolResult
from tools.document.workbook_search import search_xlsx_cells
from tools.engineering.pv_strings import check_pv_string_design
from tools.verification.test_matrix import RequiredTest, TestObservation, audit_test_matrix

class Session(SessionStub):
    def __init__(self,data) -> None: self.data=data
    async def read_file(self, path: str, /) -> bytes: return self.data

class PTOTests(unittest.TestCase):
    def workbook(self):
        w=Workbook(); s=active_sheet(w);s.title='Current';s.append(['Model','Note']);s.append(['ABC-1','abc-1 in note']);s.append(['ABC-10','=A2']);t=w.create_sheet('Archive');t.sheet_state='hidden';t.append(['abc-1']);b=io.BytesIO();w.save(b);w.close();return ToolContext(Session(b.getvalue()))

    def test_search_exact_and_contains(self) -> None:
        c=self.workbook();a=expect_dict(asyncio.run(search_xlsx_cells('w',['ABC-1'],c,match='exact',limit=1)));self.assertEqual(a['matching_cells'],2);self.assertEqual(a['matches'][0]['cell'],'A2');self.assertEqual(a['next_offset'],1)
        b=expect_dict(asyncio.run(search_xlsx_cells('w',['ABC-1'],c,match='exact',offset=1)));self.assertEqual(b['matches'][0]['sheet'],'Archive');self.assertIsNone(b['next_offset'])
        a=expect_dict(asyncio.run(search_xlsx_cells('w',['ABC-1','ABC'],c)));self.assertEqual(a['matching_cells'],4);self.assertEqual(a['term_counts'],{'ABC-1':4,'ABC':4})
        a=expect_dict(asyncio.run(search_xlsx_cells('w',['=A2'],c,mode='formula',match='exact')));self.assertEqual(a['matches'][0]['cell'],'B3')
        self.assertEqual(expect_dict(asyncio.run(search_xlsx_cells('w',['=A2'],c,match='exact')))['matching_cells'],0)
        self.assertIsInstance(asyncio.run(search_xlsx_cells('w',['A','a'],c)),ToolResult)
        self.assertIsInstance(asyncio.run(search_xlsx_cells('w',['A'],c,sheets=['Absent'])),ToolResult)

    def test_search_limits(self) -> None:
        w=Workbook();active_sheet(w)['ZZ1000']='value';b=io.BytesIO();w.save(b);w.close()
        self.assertIsInstance(asyncio.run(search_xlsx_cells('w',['value'],ToolContext(Session(b.getvalue())))),ToolResult)
        w=Workbook();s=active_sheet(w)
        for _ in range(50):s.append(['X'*1000])
        b=io.BytesIO();w.save(b);w.close();c=ToolContext(Session(b.getvalue()));offset=0;seen=[]
        while offset is not None:
            out=expect_dict(asyncio.run(search_xlsx_cells('w',['X'],c,offset=offset,limit=40)));self.assertEqual(out['matching_cells'],50);self.assertLess(len(json.dumps(out)),17000)
            seen.extend(x['cell'] for x in out['matches']);self.assertTrue(all(x['truncated'] for x in out['matches']));offset=out['next_offset']
        self.assertEqual(seen,[f'A{i}' for i in range(1,51)])

    def pv(self, *, voc_coefficient_pct_c: float = -.3, max_dc_voltage_v: float = 840,
           design_isc_multiplier: float = 1.25, vmp_coefficient_pct_c: float | None = None,
           maximum_cell_temp_c: float | None = None, per_input_max_operating_a: float | None = None,
           inverter_ac_kw: float | None = None) -> dict | ToolResult:
        return check_pv_string_design(module_voc_v=50,module_vmp_v=40,module_isc_a=12,
            module_imp_a=10,module_power_w=400,modules_per_string=15,strings_per_input=[3,4],
            voc_coefficient_pct_c=voc_coefficient_pct_c,minimum_cell_temp_c=-15,
            max_dc_voltage_v=max_dc_voltage_v,max_operating_current_a=70,max_short_circuit_current_a=100,
            mppt_min_v=500,mppt_max_v=750,design_isc_multiplier=design_isc_multiplier,
            vmp_coefficient_pct_c=vmp_coefficient_pct_c,maximum_cell_temp_c=maximum_cell_temp_c,
            per_input_max_operating_a=per_input_max_operating_a,inverter_ac_kw=inverter_ac_kw)

    def test_pv_distinct_currents_and_temperature(self) -> None:
        a=expect_dict(self.pv());self.assertEqual(a['cold_string_voc_v'],840);self.assertTrue(a['voc_within_rating']);self.assertEqual(a['reference_string_vmp_v'],600);self.assertIsNone(a['temperature_vmp_range']);self.assertEqual(a['dc_nameplate_kw'],42)
        t=a['inverter_total'];self.assertEqual((t['operating_a'],t['raw_isc_a'],t['design_isc_a']),(70,84,105));self.assertTrue(t['raw_isc_within_rating']);self.assertFalse(t['design_isc_within_rating_if_applicable']);self.assertIsNone(a['inputs'][0]['operating_within_rating'])
        a=expect_dict(self.pv(vmp_coefficient_pct_c=-.4,maximum_cell_temp_c=75,per_input_max_operating_a=35,inverter_ac_kw=35))
        self.assertEqual(a['dc_ac_ratio'],1.2);self.assertFalse(a['inputs'][1]['operating_within_rating']);self.assertEqual(a['temperature_vmp_range'],{'min_v':480.,'max_v':696.,'within_mppt':False})
        self.assertIsInstance(self.pv(voc_coefficient_pct_c=1),ToolResult)
        self.assertIsInstance(self.pv(design_isc_multiplier=.9),ToolResult)
        self.assertFalse(expect_dict(self.pv(max_dc_voltage_v=839.999))['voc_within_rating'])

    def test_matrix_statuses(self):
        ids=['good','failed','missing','undated','future','duplicate','wrong_unit','unknown','stated_fail']; cutoff=date(2025,1,2)
        req=[RequiredTest(asset='A',test=i,basis='Procedure §1',maximum=2,unit='s') for i in ids]
        def obs(i: str, *, record_date: date | None = cutoff,
                disposition: Literal['pass', 'fail', 'unknown', 'not_performed'] = 'pass',
                value: float = 2, unit: str = 's') -> TestObservation:
            return TestObservation(asset='A',test=i,source='Record p1',record_date=record_date,
                                   disposition=disposition,value=value,unit=unit)
        data=[obs('good'),obs('failed',value=2.00001),obs('undated',record_date=None),obs('future',record_date=date(2025,1,3)),obs('duplicate'),obs('duplicate'),obs('wrong_unit',unit='ms'),obs('unknown',disposition='unknown'),obs('stated_fail',disposition='fail',value=1),obs('extra')]
        a=expect_dict(audit_test_matrix(req,data,cutoff));self.assertEqual([r['status'] for r in a['records']],['supported_pass','failed','missing','undated','future_only','ambiguous','unverified','unverified','failed']);self.assertEqual(a['unrequested_observations'],1);self.assertFalse(a['all_required_supported']);self.assertEqual(a['records'][0]['numeric_pass'],True)
        b=expect_dict(audit_test_matrix(req,data,cutoff,limit=2));self.assertEqual(b['counts'],a['counts']);self.assertEqual(b['next_offset'],2)
        self.assertIsInstance(audit_test_matrix([*req, req[0]],data,cutoff),ToolResult)
        self.assertTrue(expect_dict(audit_test_matrix(req[:1],data[:1],cutoff))['all_required_supported'])

    def test_matrix_no_numeric_and_date_conflict(self) -> None:
        r=RequiredTest(asset='A',test='visual',basis='Procedure');o=TestObservation(asset='A',test='visual',source='Record',record_date=date(2025,1,1),disposition='pass');cutoff=date(2025,1,2)
        self.assertTrue(expect_dict(audit_test_matrix([r],[o],cutoff))['all_required_supported'])
        self.assertEqual(expect_dict(audit_test_matrix([r],[o,o.model_copy(update={'record_date':None})],cutoff))['counts'],{'ambiguous':1})
        self.assertEqual(expect_dict(audit_test_matrix([r],[o,o.model_copy(update={'record_date':date(2025,1,3)})],cutoff))['counts'],{'supported_pass':1})
        self.assertIsInstance(audit_test_matrix([r.model_copy(update={'maximum':5})],[o],cutoff),ToolResult)
