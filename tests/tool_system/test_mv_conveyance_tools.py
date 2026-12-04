from support import active_sheet
from support import SessionStub, expect_dict
import asyncio
import io
import math
import unittest
from decimal import Decimal
from openpyxl import Workbook,load_workbook
from tool_system.types import ToolContext,ToolResult
from tools.engineering.mv_conveyance import PullSection,Trench,TrenchBasis,calculate_cable_pull,calculate_trench_takeoff
from tools.engineering.construction_cost import CostAlternative,ProfitFactor,BondTier,calculate_construction_rollup
from tools.document.table_lookup import Lookup,lookup_discrete_xlsx
from tools.document.formula_editor import FormulaFill,write_xlsx_formulas

class Session(SessionStub):
    def __init__(self,files) -> None: self.files=files
    async def read_file(self, path: str, /) -> bytes: return self.files[path]
    async def write_file(self, path: str, content: bytes | str, /) -> int: self.files[path]=content.encode() if isinstance(content, str) else content;return len(self.files[path])

def workbook():
    w=Workbook(); s=active_sheet(w);s.title='Ratings';s.append(['Manufacturer title']);s.append(['size','depth','rho','ampacity'])
    for d,r,a in [(30,60,300),(30,90,280),(48,60,290),(48,90,270)]:s.append(['X',d,r,a])
    s.append(['Y',30,60,200]);s.append(['Y',48,90,180]);s.append(['Z',30,60,100]);s.append(['Z',30,60,101])
    s=w.create_sheet('Markups');s.append(['rate',10]);s=w.create_sheet('Costs');s.append(['amount','result']);s.append([100]);s.append([200]);s['A2'].number_format='0.00'
    b=io.BytesIO();w.save(b);w.close();return b.getvalue()

class MVTests(unittest.TestCase):
    def pull(self, sections: list[PullSection], *, reel_length_ft: float = 2500,
             tension_cap_lb: float = 10000) -> dict | ToolResult:
        return calculate_cable_pull(sections, cable_od_in=1, single_cable_weight_lb_ft=1,
            conductor_cmil=200000, tension_per_cmil=.006, effective_conductors=2,
            tension_cap_lb=tension_cap_lb, sidewall_limit_lb_ft=600, feed_tension_lb=100,
            min_bend_radius_in=12, reel_length_ft=reel_length_ft)

    def test_pull_both_directions(self) -> None:
        s=PullSection(kind='straight',length_ft=100,friction=.35,conduit_id_in=4)
        b=PullSection(kind='bend',angle_deg=90,radius_ft=3,friction=.35,conduit_id_in=4)
        out=expect_dict(self.pull([s,b]));wc=1+4/27; a=100+wc*.35*3*100; factor=math.exp(wc*.35*math.pi/2)
        self.assertAlmostEqual(out['forward']['max_tension_lb'],a*factor)
        self.assertAlmostEqual(out['reverse']['max_tension_lb'],100*factor+a-100)
        self.assertAlmostEqual(out['forward']['max_sidewall_lb_ft'],(3*wc-2)*a*factor/9)
        self.assertEqual(out['lower_tension_direction'],'reverse')
        self.assertEqual(out['feasible_directions'],['forward','reverse'])
        self.assertAlmostEqual(out['length_ft'],100+3*math.pi/2)

    def test_pull_failures_and_triangle(self) -> None:
        s=PullSection(kind='straight',length_ft=100,friction=.35,conduit_id_in=3)
        self.assertIn([0,'jamming'],expect_dict(self.pull([s]))['geometry_issues'])
        self.assertFalse(expect_dict(self.pull([s]))['feasible_directions'])
        s.conduit_id_in=2.6
        out=expect_dict(self.pull([s])); self.assertAlmostEqual(out['preferred_sections'][0]['weight_factor'],1/math.sqrt(1-(1/1.6)**2));self.assertIn([0,'fill'],out['geometry_issues'])
        self.assertIsInstance(self.pull([s.model_copy(update={'conduit_id_in':2.})]),ToolResult)
        b=PullSection(kind='bend',angle_deg=90,radius_ft=.5,friction=.35,conduit_id_in=4)
        self.assertIn([0,'minimum_bend_radius'],expect_dict(self.pull([b]))['geometry_issues'])
        self.assertIn([None,'reel_length'],expect_dict(self.pull([s],reel_length_ft=10))['geometry_issues'])
        self.assertEqual(expect_dict(self.pull([s.model_copy(update={'conduit_id_in':4.})],tension_cap_lb=100))['feasible_directions'],[])

    def basis(self):
        return TrenchBasis(duct_gap_in=3,encasement_margin_in=3,working_margin_in=6,bedding_in=3,sand_cover_in=3,db_width_in=8,db_height_factor=2.155,protection_depth_ft=5,pavement_extra_width_ft=2,spacer_interval_ft=5,tie_interval_ft=3,tie_inset_in=3,narrow_bars=4,wide_bars=6,wide_threshold_in=30,bar_weight_lb_ft=.668,tie_weight_lb_ft=.376)

    def test_trench_geometry_and_sharing(self) -> None:
        s=Trench(id='S',method='encased',length_ft=60,cover_in=48,duct_rows=2,duct_cols=2,duct_od_in=6,shares=2,pavement_length_ft=30,protection='slope',slope_h_per_v=1.5,groundwater_depth_ft=4,reinforced=True)
        out=expect_dict(calculate_trench_takeoff([s],self.basis()));r=out['segments'][0];q=r['allocated'];w=21/12;d=48/12+w+.25;bottom=w+1
        self.assertAlmostEqual(q['excavation_cy'],(bottom+1.5*d)*d*60/27/2)
        self.assertAlmostEqual(q['concrete_cy'],(w*w-4*math.pi*.5**2/4)*60/27/2)
        self.assertAlmostEqual(q['rebar_lb'],(4*.668*60+21*2*(2*w-.5)*.376)/2)
        self.assertEqual(q['duct_ft'],120);self.assertEqual(q['spacers'],26);self.assertEqual(q['dewatering_ft'],30)
        self.assertAlmostEqual(q['pavement_sy'],30*(bottom+3*d+2)/9/2)
        self.assertFalse(out['flags'])

    def test_trench_unencased_and_unknown(self) -> None:
        s=Trench(id='A',method='unencased',length_ft=27,cover_in=72,duct_od_in=6)
        out=expect_dict(calculate_trench_takeoff([s],self.basis()));self.assertIn(['A','groundwater_unknown'],out['flags']);self.assertIn(['A','protection_required'],out['flags'])
        self.assertIsNone(out['totals']['dewatering_ft']);self.assertAlmostEqual(out['totals']['sand_cy'],1.5*(.5+.75)-.25)
        d=Trench(id='B',method='direct_burial',length_ft=27,cover_in=36,cable_od_in=1.5,groundwater_depth_ft=10)
        q=expect_dict(calculate_trench_takeoff([d],self.basis()))['totals'];self.assertEqual(q['duct_ft'],0);self.assertEqual(q['direct_burial_trenching_ft'],27);self.assertAlmostEqual(q['sand_cy'],8/12*(1.5*2.155/12+.5))

    def test_discrete_lookup(self) -> None:
        session=Session({'w.xlsx':workbook()});c=ToolContext(session)
        q=[Lookup(id='a',exact={'size':'X'},next_higher={'depth':31,'rho':61}),Lookup(id='b',exact={'size':'X'},next_lower={'depth':40,'rho':89}),Lookup(id='c',exact={'size':'X'},next_higher={'depth':49}),Lookup(id='d',exact={'size':'Y'},next_higher={'depth':31,'rho':60}),Lookup(id='e',exact={'size':'Z'})]
        r=expect_dict(asyncio.run(lookup_discrete_xlsx('w.xlsx','Ratings',2,q,['ampacity'],c)))['results']
        self.assertEqual([x['status'] for x in r],['found','found','out_of_range','not_found','ambiguous']);self.assertEqual(r[0]['values']['ampacity'],270);self.assertEqual(r[1]['values']['ampacity'],300)

    def test_cost_rollup(self) -> None:
        a=CostAlternative(id='a',length_ft=Decimal(100),labor_usd=Decimal(100),equipment_usd=Decimal(0),material_usd=Decimal(0),subcontract_usd=Decimal(0),selected=True)
        b=a.model_copy(update={'id':'b','selected':False,'labor_usd':Decimal(200)})
        factors=[ProfitFactor(name='a',weight=Decimal('.4'),rate_pct=Decimal(10)),ProfitFactor(name='b',weight=Decimal('.6'),rate_pct=Decimal(20))]
        tiers=[BondTier(width_usd=Decimal(100),rate_pct=Decimal(2)),BondTier(width_usd=None,rate_pct=Decimal(1))]
        out=expect_dict(calculate_construction_rollup([a,b],Decimal(10),Decimal(5),factors,tiers,Decimal(3),Decimal('1.04'),Decimal(5),Decimal(6)))
        base=Decimal('100')*Decimal('1.1')*Decimal('1.05')*Decimal('1.16');premium=(2+(base-100)*Decimal('.01'))*Decimal('1.03')
        self.assertEqual(Decimal(out['selected_prebond_usd']),base);self.assertEqual(Decimal(out['premium_usd']),premium)
        total=(base+premium)*Decimal('1.04')*Decimal('1.05')*Decimal('1.06')
        self.assertAlmostEqual(float(out['alternatives'][0]['total_project_cost_usd']),float(total),places=6)
        self.assertAlmostEqual(float(out['alternatives'][1]['total_project_cost_usd']),2*float(total),places=6)

    def test_formula_translation_and_failure(self) -> None:
        session=Session({'w.xlsx':workbook()});c=ToolContext(session)
        f=FormulaFill(start='B2',end_row=3,formula='=A2*(1+Markups!$B$1/100)')
        out=expect_dict(asyncio.run(write_xlsx_formulas('w.xlsx','out.xlsx','Costs',[f],c)));self.assertEqual(out['formula_cells'],2)
        w=load_workbook(io.BytesIO(session.files['out.xlsx']));self.assertEqual(w['Costs']['B3'].value,'=A3*(1+Markups!$B$1/100)');self.assertEqual(w['Costs']['A2'].number_format,'0.00');w.close()
        before=session.files['out.xlsx']
        for formula in ['=WEBSERVICE("https://example.invalid")','=[other.xlsx]Sheet1!A1','=NoSheet!A1','=XFD1','=A0']:
            out=asyncio.run(write_xlsx_formulas('out.xlsx','out.xlsx','Costs',[FormulaFill(start='B2',formula=formula)],c,True));self.assertIsInstance(out,ToolResult);self.assertEqual(session.files['out.xlsx'],before)
        self.assertIsInstance(asyncio.run(write_xlsx_formulas('out.xlsx','out.xlsx','Costs',[f],c)),ToolResult)
