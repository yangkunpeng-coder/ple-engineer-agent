"""Independent examples for bounded scheduling and temporary-works screens."""
from support import SessionStub
from support import RawToolArgs
import json
import unittest
from tool_system.executor import ToolExecutor
from tool_system.loader import load_python_tools
from tool_system.registry import ToolRegistry
from tool_system.types import ToolContext

class Session(SessionStub):
    def __init__(self) -> None:self.files={}
    async def log(self, message: str, /) -> None:pass
    async def read_file(self, path: str, /) -> bytes:return self.files[path]
    async def write_file(self, path: str, data: bytes | str, /) -> int:
        self.files[path]=data.encode() if isinstance(data,str) else data
        return len(self.files[path])

class ConstructionTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self) -> None:
        r=ToolRegistry();load_python_tools(r,['tools.optimization.resource_programme','tools.engineering.temporary_works'])
        self.session=Session();self.ex=ToolExecutor(r,ToolContext(self.session))
    async def call(self,name,**args):
        r=await self.ex.execute(name,args);self.assertTrue(r.ok,r.content);return json.loads(r.content)
    def store(self,path,data):self.session.files[path]=json.dumps(data).encode()
    def programme(self) -> RawToolArgs:
        def package(g):return dict(id=g,activities=[dict(id=g+'a',offset=0,duration=2,daily={'crane':3,'crew':1}),dict(id=g+'b',offset=5,duration=1,daily={'crane':1,'crew':1})],reservations=[dict(resource='stock',start=0,end=6,amount=7),dict(resource='stock',start=6,end=8,amount=3)])
        return dict(horizon=20,capacities={'crane':4,'crew':2,'stock':10},packages=[package('x'),package('y')],edges=[dict(before='xa',after='xb',lag=3),dict(before='xb',after='ya')])
    async def test_plan_replay_reservations_and_lags(self) -> None:
        self.store('/p.json',self.programme());a=await self.call('schedule_resource_packages',programme_path='/p.json',output_path='/out.json')
        self.assertEqual(a['status'],'feasible');self.assertEqual(a['activity_count'],4);self.assertEqual(a['finish_day'],12);self.assertFalse(a['optimal'])
        raw=json.loads(self.session.files['/out.json']);self.assertEqual(raw['package_starts'],{'x':0,'y':6});self.assertEqual(raw['daily_resources']['stock'][6:8],[10,10]);self.assertEqual(raw['reservation_finish_day'],14)
        audit=await self.call('audit_resource_packages',programme_path='/p.json',starts_path='/out.json');self.assertTrue(audit['valid']);self.assertEqual(audit['resource_peaks']['stock']['peak'],10)
    async def test_invalid_schedule_and_no_partial_overwrite(self) -> None:
        self.store('/p.json',self.programme());self.store('/s.json',{'package_starts':{'x':0,'y':0}})
        a=await self.call('audit_resource_packages',programme_path='/p.json',starts_path='/s.json');self.assertFalse(a['valid']);self.assertIn('precedence',{x['kind'] for x in a['violation_examples']});self.assertIn('resource',{x['kind'] for x in a['violation_examples']})
        self.store('/out.json',{'old':True});a=await self.call('schedule_resource_packages',programme_path='/p.json',output_path='/out.json',check_budget=1);self.assertEqual(a['status'],'budget_exhausted');self.assertEqual(json.loads(self.session.files['/out.json']),{'old':True})
        self.store('/s.json',{'package_starts':{'x':0}});r=await self.ex.execute('audit_resource_packages',dict(programme_path='/p.json',starts_path='/s.json'));self.assertFalse(r.ok)
    async def test_impossible_profile_and_internal_lag(self) -> None:
        p=self.programme();p['capacities']['stock']=5;self.store('/p.json',p);a=await self.call('schedule_resource_packages',programme_path='/p.json',output_path='/out.json');self.assertEqual(a['status'],'infeasible_fixed_package_resource');self.assertNotIn('/out.json',self.session.files)
        p['edges'][0]['lag']=4;self.store('/p.json',p);r=await self.ex.execute('schedule_resource_packages',dict(programme_path='/p.json',output_path='/out.json'));self.assertFalse(r.ok);self.assertIn('offsets',r.content)
    async def test_shoring_and_lateral(self) -> None:
        a=await self.call('screen_shoring_options',area_sf=400,clear_height_ft=12,assembly_depth_ft=1,slab_weight_psf=150,formwork_psf=10,live_load_psf=30,protective_deck_psf=10,wind_exposed_sf=100,wind_psf=8,notional_fraction=.02,posts=[dict(id='short',extension_ft=10,capacity_lb=10000,cost=2),dict(id='long',extension_ft=12,capacity_lb=5000,cost=5)],spacings_ft=[4,5,6],brace_capacity_lb=1000,brace_cost=3,reshore_spacing_ft=8,reshore_unit_cost=4)
        self.assertEqual(a['design_load_psf'],200);self.assertEqual(a['best']['spacing_ft'],5);self.assertEqual(a['best']['posts'],16);self.assertEqual(a['best']['cost'],80);self.assertEqual(a['bracing']['braced_bays'],2);self.assertEqual(a['reshore']['posts'],7)
    def scaffold_args(self):
        return dict(face_length_ft=21,height_ft=27,systems=[dict(id='narrow',base_width_ft=4,bay_length_ft=7,lift_height_ft=6,leg_ultimate_lb=10000,frame_weight_lb=60,frame_cost=4)],intended_load_per_bay_lb=1000,capacity_factor=4,plank_width_in=10,plank_length_ft=9,plank_ultimate_lb=1500,plank_weight_lb=40,plank_cost=1,min_platform_width_in=18,ratio_limit=4,narrow_width_ft=3,narrow_tie_interval_ft=20,wide_tie_interval_ft=26,horizontal_tie_interval_ft=30,tie_cost=2,guardrail_cost=1,platform_levels=2,loaded_platform_levels=1,bearing_area_per_leg_sf=1,allowable_bearing_psf=2000,front_edge_gap_in=16,max_front_gap_in=14,guardrail_height_in=42,min_guardrail_height_in=38,max_guardrail_height_in=45,min_end_overhang_in=6,max_end_overhang_in=12,min_overlap_in=12)
    async def test_scaffold_quantity_ties_and_leg_capacity(self) -> None:
        a=await self.call('screen_scaffold_options',**self.scaffold_args());b=a['best'];self.assertEqual(b['bays'],3);self.assertEqual(b['frames'],20);self.assertEqual(b['planks_per_bay'],3);self.assertEqual(b['tie_levels_ft'],[18]);self.assertEqual(b['ties'],2);self.assertEqual(b['guardrails'],16);self.assertTrue(b['front_edge_guardrail']);self.assertEqual(b['planks'],18);self.assertEqual(b['cost'],118);self.assertEqual(b['bearing_pressure_psf'],770)
        args=self.scaffold_args();args['plank_length_ft']=10;a=await self.call('screen_scaffold_options',**args);self.assertIsNone(a['best']);self.assertIn('end_overhang_needs_restraint_or_protection',a['options'][0]['reasons'])
    async def test_crane_linear_capacity_and_exclusion(self) -> None:
        a=await self.call('screen_crane_positions',target_x_ft=0,target_y_ft=0,pick_weight_lb=1200,chart=[dict(radius_ft=10,capacity_lb=2000),dict(radius_ft=30,capacity_lb=1000)],positions=[dict(id='ok',x_ft=12,y_ft=16,max_radius_ft=30,line_distance_ft=45),dict(id='line',x_ft=12,y_ft=16,max_radius_ft=30,line_distance_ft=25),dict(id='too_far',x_ft=31,y_ft=0,max_radius_ft=40,line_distance_ft=50)],minimum_approach_ft=10)
        self.assertEqual(a['best']['position'],'ok');self.assertEqual(a['best']['radius_ft'],20);self.assertEqual(a['best']['rated_capacity_lb'],1500);self.assertEqual(a['best']['demarcated_radius_ft'],30);self.assertFalse(a['options'][1]['passes_screen']);self.assertIsNone(a['options'][2]['rated_capacity_lb'])
