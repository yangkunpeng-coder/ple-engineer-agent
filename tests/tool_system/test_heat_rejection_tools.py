"""Independent arithmetic and input-boundary tests, without task-specific data."""
from support import SessionStub
from support import RawToolArgs
import json
import math
import unittest
from tool_system.executor import ToolExecutor
from tool_system.loader import load_python_tools
from tool_system.registry import ToolRegistry
from tool_system.types import ToolContext
from tools.engineering.cooling_plant import _evap, _psat

class Session(SessionStub):
    def __init__(self) -> None: self.files={}
    async def log(self, message: str, /) -> None: pass
    async def read_file(self, path: str, /) -> bytes: return self.files[path]
    async def write_file(self, path: str, data: bytes | str, /) -> int: self.files[path]=data.encode() if isinstance(data,str) else data; return len(self.files[path])

class HeatRejectionTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self) -> None:
        r=ToolRegistry();load_python_tools(r,['tools.engineering.weather_bins','tools.engineering.idf_data','tools.engineering.life_cycle','tools.engineering.cooling_plant','tools.engineering.cooling_chemistry']);self.s=Session();self.ex=ToolExecutor(r,ToolContext(self.s))
    async def call(self,name,**args):
        r=await self.ex.execute(name,args);self.assertTrue(r.ok,r.content);return json.loads(r.content)
    async def test_weather_filter_and_midpoints(self) -> None:
        self.s.files['w']=b'STATION,REPORT_TYPE,HourlyDryBulbTemperature,HourlyWetBulbTemperature,HourlyStationPressure\n1,FM-15,60,59,28\n1,FM-16,61,60,30\n1,SOD,100,80,29\n2,FM-15,90,80,29\n1,FM-15,80s,70,29\n1,FM-15,70,,29\n'
        a=await self.call('build_weather_scenarios',paths=['w'],station='1',output_path='o',annual_hours=8760)
        self.assertEqual(a['accepted'],2);self.assertEqual(a['counts']['filtered'],2);self.assertEqual(a['counts']['invalid_temperature'],2);self.assertAlmostEqual(a['wet_bulb_1pct_f'],59.99);self.assertAlmostEqual(a['pressure_pa'],29*3386.389)
        b=json.loads(self.s.files['o']);self.assertEqual(sum(x['hours'] for x in b['scenarios']),8760);self.assertEqual(b['scenarios'][1]['wet_bulb_f'],61);self.assertEqual(b['scenarios'][1]['dry_bulb_f'],62.5)
        a=await self.call('build_weather_scenarios',paths=['w'],station='1',output_path='o',accept_s_flag=True);self.assertEqual(a['accepted'],3)
    async def test_idf_references_and_quoted_fields(self) -> None:
        self.s.files['i']=b'! header\nChiller:Electric:EIR, "a,b", 1000, 3, 7, 30, 0.1, 0.2, cap, eir, plr;\nCurve:Quadratic, cap, 1,0,0,0,1;\nCurve:Quadratic, eir,1,0,0,0,1;\nCurve:Quadratic,plr,0,1,0,0,1;\nOther, x, "a;!b", ;'
        a=await self.call('read_idf_objects',path='i',names=['A,B','x']);self.assertEqual(len(a['objects']),5);self.assertEqual(a['objects'][1]['fields'],['a;!b','']);self.assertFalse(a['missing'])
        self.s.files['i']+=b'Curve:Quadratic,cap,1,0,0,0,1;';r=await self.ex.execute('read_idf_objects',dict(path='i',names=['cap']));self.assertFalse(r.ok)
    async def test_lcc_delayed_replacement_and_salvage(self) -> None:
        a=await self.call('calculate_life_cycle_cost',investment=100,discount_rate=0,construction_years=1,study_years=8,recurring_costs=[dict(name='electricity',annual_cost=10,upv_start=1,upv_end=8),dict(name='water',annual_cost=5,real_escalation=0)],replacement_items=[dict(name='cell',installed_cost=20,life_years=4,quantity=2)],basic_design_lcc=300)
        self.assertEqual(a['pv_replacement'],40);self.assertEqual(a['pv_salvage'],10);self.assertEqual(a['replacements'][0]['replacement_years'],[5]);self.assertEqual(a['lcc'],235);self.assertEqual(a['net_savings'],65)
        a=await self.call('calculate_life_cycle_cost',investment=0,discount_rate=.05,construction_years=1,study_years=3,recurring_costs=[dict(name='water',annual_cost=100,real_escalation=.02)],replacement_items=[]);self.assertAlmostEqual(a['lcc'],100*sum((1.02/1.05)**y for y in (2,3)))
    async def test_chemistry_limits(self) -> None:
        args=dict(makeup_calcium_mg_l=40,makeup_tds_mg_l=500,circulating_alkalinity_mg_l_caco3=100,makeup_silica_mg_l=30,silica_limit_mg_l=90,return_temp_f=90,temperature_factors=[[80,2.1],[100,1.9]],minimum_psi=5,cycles=3)
        a=await self.call('check_cooling_water_cycles',**args);self.assertAlmostEqual(a['factor_b'],2);self.assertEqual(a['silica_limit_coc'],3);self.assertAlmostEqual(a['psi'],2*(9.3+(math.log10(1500)-1)/10+2-(math.log10(40*2.497*3)-.4)-2)-(1.465*2+4.54));args['cycles']=a['psi_limit_coc'];b=await self.call('check_cooling_water_cycles',**args);self.assertAlmostEqual(b['psi'],5)
        args['return_temp_f']=150;r=await self.ex.execute('check_cooling_water_cycles',args);self.assertFalse(r.ok)
    def model(self) -> RawToolArgs:
        c=dict(coefficients=[1,0,0,0,0,0],x_bounds=[0,20],y_bounds=[0,60]);p=dict(coefficients=[0,1,0],x_bounds=[0,1.1]);ch=dict(count=2,reference_kw=1000,cop=5,chilled_water_f=44,min_cws_f=55,max_cws_f=100,min_flow_gpm=500,max_flow_gpm=1500,min_plr=.2,max_plr=1.1,min_unload_plr=.2,capft=c,eirft=c,eirfplr=p)
        t=dict(nominal_gpm=1000,min_gpm=500,max_gpm=1500,full_fan_kw=10,full_air_cfm=100000,min_air_ratio=.3,free_convection_fraction=.15,york_coefficients=[0]*9+[3]+[0]*17,wet_bulb_bounds_c=[-30,30],range_bounds_c=[.1,30],approach_bounds_c=[.1,60],water_ratio_bounds=[.5,1.5],max_liquid_gas_ratio=8)
        return dict(chiller=ch,pump=dict(reference_gpm=1000,static_head_ft=20,friction_head_ft=20,pump_efficiency=.8,motor_efficiency=.9),designs=[dict(id='a',tower=t,cells=2,total_flow_gpm=2000,floor_f=65,offset_f=4,cycles=3,drift_percent=.002)],pressure_pa=100000,scenarios=[dict(wet_bulb_f=75,dry_bulb_f=90,hours=100,load_tons=200),dict(wet_bulb_f=55,dry_bulb_f=70,hours=200,load_tons=300)],sizing_points=[dict(wet_bulb_f=85,dry_bulb_f=100,load_tons=500,forced_chillers=2,forced_cells=2,full_speed=True)],loss_factor_per_f=.001)
    async def test_heat_rejection_rollups_and_sizing_exclusion(self) -> None:
        self.s.files['m']=json.dumps(self.model()).encode();a=await self.call('simulate_heat_rejection',model_path='m',output_path='o');b=json.loads(self.s.files['o'])['results'][0];s=b['summary'];r=b['scenarios'];self.assertEqual(s['hours'],300);self.assertEqual(r[0]['chillers_on'],1);self.assertEqual(r[1]['chillers_on'],2)
        # At 75 F wet bulb, one chiller and both cells give ratio .5, full-speed approach 2.7 F; target is 79 F.
        self.assertAlmostEqual(r[0]['cws_f'],79,places=5);self.assertAlmostEqual(r[0]['chiller_kw'],200*3.516852842/5,places=6);self.assertEqual(s['peak_coincident_kw'],max(x['total_kw'] for x in r));self.assertGreater(s['sizing_points'][0]['total_kw'],s['peak_coincident_kw']);self.assertAlmostEqual(s['total_kwh'],s['chiller_kwh']+s['fan_kwh']+s['pump_kwh']);self.assertAlmostEqual(s['makeup_kgal'],s['evaporation_kgal']+s['drift_kgal']+s['blowdown_kgal']);self.assertAlmostEqual(r[0]['loss_factor_evaporation_gpm'],.001*r[0]['flow_gpm']*r[0]['range_f']);self.assertEqual(a['scenario_count'],2)
    async def test_invalid_geometry_and_no_overwrite(self) -> None:
        m=self.model();m['designs'][0]['tower']['water_ratio_bounds']=[.9,1.0];m['designs'][0]['total_flow_gpm']=2600;self.s.files['m']=json.dumps(m).encode();a=await self.call('simulate_heat_rejection',model_path='m',output_path='o');self.assertIn('water_ratio_limit',a['summaries'][0]['violations']);prior=self.s.files['o'];m['scenarios'][0]['hours']=0;self.s.files['m']=json.dumps(m).encode();r=await self.ex.execute('simulate_heat_rejection',dict(model_path='m',output_path='o'));self.assertFalse(r.ok);self.assertEqual(self.s.files['o'],prior)
    async def test_psychrometric_and_schema(self) -> None:
        self.assertAlmostEqual(_psat(20),2338.8,delta=1);self.assertGreater(_evap(90,70,100000,100000,1000),0);self.assertEqual(_evap(90,70,100000,0,1000),0)
        a=await self.call('describe_heat_rejection_model');self.assertIn('designs',a['properties']);self.assertLess(len(json.dumps(a)),15000)
