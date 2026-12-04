from support import SessionStub, expect_dict
import asyncio
import io
import itertools
import math
import random
import unittest
from decimal import Decimal
from ezdxf.filemanagement import read
from tool_system.types import ToolContext, ToolResult
from tools.engineering.cable_thermal import Duct, CableHeatCase, ThermalGeometry, calculate_duct_mutual_heating, calculate_cable_heat_balance
from tools.engineering.cable_options import Circuit, Candidate, Wire, Raceway, Price, screen_cable_candidates
from tools.optimization.cable_program import Programme, _optimize, optimize_cable_program
from tools.cad_bim.dxf_table import write_dxf_schedule

class Session(SessionStub):
    def __init__(self,files) -> None:self.files=files
    async def read_file(self, path: str, /) -> bytes:return self.files[path]
    async def write_file(self, path: str, content: bytes | str, /) -> int:self.files[path]=content.encode() if isinstance(content, str) else content;return len(self.files[path])

class CableTests(unittest.TestCase):
    def test_mutual_heating(self) -> None:
        ds=[Duct(id='a',x_m=0,depth_m=1,operating_current_a=100,resistance_ohm_per_kft_at_tc=.1),Duct(id='b',x_m=.3,depth_m=1,reserved=True)]
        out=expect_dict(calculate_duct_mutual_heating(ds,.6))
        self.assertEqual(out['ducts'][0]['mutual_rise_k'],0)
        self.assertAlmostEqual(out['ducts'][1]['mutual_rise_k'],3*100**2*.1/304.8*.6/(2*math.pi)*math.log(math.hypot(.3,2)/.3))
        self.assertIsInstance(calculate_duct_mutual_heating([ds[0],ds[0]],.6),ToolResult)
        ds[1].operating_current_a=50;ds[1].resistance_ohm_per_kft_at_tc=.2
        self.assertGreater(expect_dict(calculate_duct_mutual_heating(ds,.6))['ducts'][0]['mutual_rise_k'],0)

    def test_heat_balance(self) -> None:
        kw=dict(id='r',installation='raceway',ambient_c=45,conductor_temp_c=90,terminal_ampacity_a=140,ccc=6,resistance_75_ohm_per_kft=.1,resistance_temp_coefficient=.004,raceway_reference_ampacity_a=200)
        a=CableHeatCase.model_validate(kw)
        out=expect_dict(calculate_cable_heat_balance([a]))['cases'][0]
        self.assertAlmostEqual(out['corrected_ampacity_a'],200*math.sqrt(.75*.5))
        self.assertAlmostEqual(out['resistance_ohm_per_kft_at_tc'],.1*1.28/1.22)
        b=a.model_copy(update=dict(id='t',installation='tray',ccc=3,tray_total_ccc=9,tray_diameter_m=.02,film_coefficient_w_m2_k=14.,solar_w_m2=1000.,solar_absorptivity=.6,tray_group_coefficient=.06,terminal_ampacity_a=100.))
        out=expect_dict(calculate_cable_heat_balance([b]))['cases'][0]
        self.assertAlmostEqual(out['external_rise_k'],600/(math.pi*14))
        self.assertAlmostEqual(out['tray_group_factor'],1.36)
        self.assertEqual(out['corrected_ampacity_a'],100)
        g=ThermalGeometry(conductor_diameter_m=.012,insulated_diameter_m=.02,duct_inside_m=.1,duct_outside_m=.11,bank_centre_depth_m=1,envelope_width_m=.8,envelope_height_m=.5,insulation_resistivity=3.5,duct_resistivity=6,earth_resistivity=.6,encasement_resistivity=.55,air_resistance_k_m_w=.4)
        c=a.model_copy(update=dict(id='d',installation='duct',geometry=g,ccc=3,mutual_rise_k=10.))
        out=expect_dict(calculate_cable_heat_balance([c]))['cases'][0]
        rca=3.5/(2*math.pi)*math.log(.02/.012)+6/(2*math.pi)*math.log(.11/.1)+.4+.6/(2*math.pi)*math.log(4/.11)-.05/(2*math.pi)*math.log(4/math.sqrt(4*.8*.5/math.pi))
        self.assertAlmostEqual(out['uncapped_ampacity_a'],math.sqrt(35/(3*.1*1.28/1.22/304.8*rca)))
        self.assertEqual(expect_dict(calculate_cable_heat_balance([c.model_copy(update={'mutual_rise_k':50.})]))['cases'][0]['corrected_ampacity_a'],0)

    def test_screen(self) -> None:
        p=Price(material=1,labor=2); t=Price(material=5,labor=6)
        wire=Wire(size='large',cmil=20000,od_in=.3,per_ft=p)
        candidate=Candidate(id='a',wire=wire,material='CU',sets=1,corrected_ampacity_a=60,resistance_ohm_per_kft=.5,reactance_ohm_per_kft=0,reference_raceway_in=1,termination_per_set_end=t,ampacity_baseline_cmil=10000)
        c=Circuit(id='c',installation='raceway',length_ft=100,voltage_v=200,phases=1,power_factor=1,design_current_a=50,vd_current_a=20,max_vd_pct=2,full_size_wires_per_set=2,egc_baseline_cmil=5000,max_sets=2,min_phase_cmil=5000,max_phase_cmil=30000,min_parallel_cmil=10000,allowed_materials=['CU'],jam_ratio_exclusion=(2.8,3.2))
        grounds=[Wire(size='g1',cmil=5000,od_in=.1,per_ft=p),Wire(size='g2',cmil=10000,od_in=.2,per_ft=p)]
        raceways=[Raceway(trade_in=1,inside_diameter_in=.9,area_in2=.64,per_ft=p),Raceway(trade_in=1.25,inside_diameter_in=1.3,area_in2=1.3,per_ft=p)]
        out=expect_dict(screen_cable_candidates(c,[candidate,candidate.model_copy(update={'id':'bad','corrected_ampacity_a':49.})],grounds,raceways))
        self.assertEqual(out['rejections'],{'ampacity':1}); r=out['candidates'][0]
        self.assertEqual(r['egc_size'],'g2');self.assertEqual(r['raceway_trade_in'],1.25);self.assertEqual(r['drop_v'],2);self.assertEqual(r['wire_length_ft'],300);self.assertEqual(r['total_usd'],1222)
        self.assertEqual(expect_dict(screen_cable_candidates(c.model_copy(update={'vd_current_a':100.}),[candidate],grounds,raceways))['rejections'],{'voltage_drop':1})

    def test_optimizer_discount_and_constraints(self):
        def choice(id,cost,length,resource,size):return dict(id=id,feasible=True,conductor_cost=cost,other_cost=0,conductor_length=length,resources={'path':resource},size_keys=[size])
        m=Programme.model_validate(dict(groups=[dict(id='a',choices=[choice('cheap',100,40,2,'a'),choice('better',105,60,1,'b')]),dict(id='b',choices=[choice('cheap',100,40,2,'a'),choice('better',105,60,1,'b')])],resource_limits={'path':3},max_distinct_sizes=1,discount_length_threshold=100,conductor_discount_fraction='.1'))
        out=_optimize(m,1000);self.assertEqual(out['status'],'optimal');self.assertEqual(out['selected'],{'a':'better','b':'better'});self.assertEqual(Decimal(out['total_cost']),189)
        self.assertEqual(_optimize(m,1)['status'],'budget_exhausted')
        m.resource_limits={'path':Decimal(1)};self.assertEqual(_optimize(m,1000)['status'],'infeasible')

    def test_optimizer_against_exhaustive(self) -> None:
        rng=random.Random(9)
        for _ in range(20):
            groups=[dict(id=str(i),choices=[dict(id=str(j),feasible=rng.random()>.1,conductor_cost=rng.randint(10,70),other_cost=rng.randint(1,8),conductor_length=rng.randint(1,10),resources={'r':rng.randint(1,4)},size_keys=[str(rng.randrange(3))]) for j in range(4)]) for i in range(4)]
            m=Programme.model_validate(dict(groups=groups,resource_limits={'r':10},max_distinct_sizes=2,discount_length_threshold=20,conductor_discount_fraction='.15'))
            expected=[]
            for path in itertools.product(*(g.choices for g in m.groups)):
                if not all(c.feasible for c in path) or len(set().union(*(set(c.size_keys) for c in path)))>2 or sum(c.resources['r'] for c in path)>10:continue
                expected.append(sum(c.other_cost for c in path)+sum(c.conductor_cost for c in path)*(Decimal('.85') if sum(c.conductor_length for c in path)>=20 else 1))
            out=_optimize(m,10000)
            if expected:self.assertTrue(out['optimal']);self.assertEqual(Decimal(out['total_cost']),min(expected))
            else:self.assertEqual(out['status'],'infeasible')

    def test_dxf_roundtrip_and_failure(self) -> None:
        session=Session({'in.csv':b'id,size,desc\nC1,1/0,"unit, west"\nC2,12,other\n','bad.csv':b'a,b\n1\n'})
        context=ToolContext(session)
        out=expect_dict(asyncio.run(write_dxf_schedule('in.csv','out.dxf','Wire schedule','P-1','E-1',context,['Legend'])))
        self.assertEqual(out['rows'],2)
        doc=read(io.StringIO(session.files['out.dxf'].decode()));texts=[e.dxf.text for e in doc.modelspace().query('TEXT')]
        self.assertTrue(any('PROJECT P-1   SHEET E-1' in x for x in texts));self.assertTrue(any(x.startswith('C1') and '1/0' in x and 'unit, west' in x for x in texts))
        self.assertEqual(len(doc.audit().errors),0)
        previous=session.files['out.dxf'];self.assertIsInstance(asyncio.run(write_dxf_schedule('bad.csv','out.dxf','t','p','s',context)),ToolResult);self.assertEqual(previous,session.files['out.dxf'])

    def test_programme_file(self) -> None:
        m=Programme.model_validate(dict(groups=[dict(id='a',choices=[dict(id='x',feasible=True,conductor_cost=100,other_cost=10,conductor_length=100)])],max_distinct_sizes=0,discount_length_threshold=100,conductor_discount_fraction='.1'))
        context=ToolContext(Session({'in.json':m.model_dump_json().encode()}))
        out=expect_dict(asyncio.run(optimize_cable_program(context,programme_path='in.json')));self.assertEqual(Decimal(out['total_cost']),100)
        self.assertIsInstance(asyncio.run(optimize_cable_program(context,programme=m,programme_path='in.json')),ToolResult)
