"""Independent analytical cases and finite-program brute-force comparison."""
from support import SessionStub
import itertools
import json
import math
import unittest
from tool_system.executor import ToolExecutor
from tool_system.loader import load_python_tools
from tool_system.registry import ToolRegistry
from tool_system.types import ToolContext


class Session(SessionStub):
    async def log(self, message: str, /) -> None: pass


class FoundationTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self) -> None:
        registry=ToolRegistry()
        load_python_tools(registry,['tools.engineering.foundations','tools.optimization.foundation_program'])
        self.ex=ToolExecutor(registry,ToolContext(Session()))
        self.layers=[dict(label='a',bottom_depth_ft=5,unit_weight_pcf=120,modulus_ksf=100),
                     dict(label='b',bottom_depth_ft=100,unit_weight_pcf=130,modulus_ksf=500)]

    async def call(self,name,**args):
        r=await self.ex.execute(name,args);self.assertTrue(r.ok,r.content);return json.loads(r.content)

    async def test_bearing_effective_weights_and_minimum(self) -> None:
        a=await self.call('calculate_footing_bearing',width_ft=4,length_ft=5,bearing_depth_ft=3,layers=self.layers,groundwater_depth_ft=4,cohesion_ksf=.2,safety_factor=3,net_service_force_kip=20,
                          factors=[dict(method='A',nc=20,nq=10,ngamma=7),dict(method='B',nc=20,nq=10,ngamma=6)])
        gamma=(120+57.6+2*67.6)/4
        self.assertAlmostEqual(a['mean_effective_unit_weight_pcf'],gamma)
        self.assertAlmostEqual(a['effective_surcharge_ksf'],.36)
        self.assertAlmostEqual(a['allowable_net_ksf'],(.2*20+.36*9+.5*gamma/1000*4*6)/3)
        self.assertEqual(a['controlling_method'],'B');self.assertEqual(a['applied_net_ksf'],1)

    async def test_three_bearing_methods_and_water_above_base(self) -> None:
        a=await self.call('calculate_footing_bearing',width_ft=4,length_ft=4,bearing_depth_ft=3,layers=self.layers,groundwater_depth_ft=1,cohesion_ksf=0,safety_factor=3,net_service_force_kip=20,drained_basis=dict(friction_angle_deg=30,terzaghi_ngamma=20))
        self.assertEqual(len(a['methods']),3)
        self.assertAlmostEqual(a['effective_surcharge_ksf'],(120+2*57.6)/1000)
        self.assertAlmostEqual(a['methods'][0]['factors']['nq'],22.46,delta=.1)
        self.assertAlmostEqual(a['methods'][1]['factors']['nq'],18.40,delta=.02)
        self.assertAlmostEqual(a['methods'][2]['factors']['ngamma'],15.07,delta=.05)
        self.assertEqual(a['allowable_net_ksf'],min(x['net_allowable_ksf'] for x in a['methods']))

    async def test_layered_midpoint_and_piers(self) -> None:
        common=dict(width_ft=4,length_ft=4,bearing_depth_ft=3,net_pressure_ksf=2,layers=self.layers,influence_depth_ft=4,step_ft=1,settlement_limit_in=2)
        a=await self.call('calculate_layered_footing_settlement',**common)
        independent=sum(12*32/(4+z)**2/E for z,E in [(0.5,100),(1.5,100),(2.5,500),(3.5,500)])
        self.assertAlmostEqual(a['total_settlement_in'],independent)
        p=dict(count=1,diameter_ft=2,depth_ft=2,stress_ratio=10,stiffness_pci=100,max_top_stress_psf=18000,min_clear_spacing_ft=1)
        a=await self.call('calculate_layered_footing_settlement',**common,pier_zone=p)
        qg=20000/(1+9*math.pi/16)
        self.assertAlmostEqual(a['pier_zone']['top_stress_psf'],qg)
        self.assertAlmostEqual(a['upper_zone_settlement_in'],qg/144/100)
        self.assertAlmostEqual(a['lower_zone_settlement_in'],sum(12*32/(4+z)**2/500 for z in (2.5,3.5)))
        self.assertTrue(a['pier_zone']['within_top_stress_limit'])

    async def test_stability_and_no_full_contact(self) -> None:
        a=await self.call('check_wall_footing_stability',width_ft=6,length_ft=12,sliding_vertical_kip=100,sliding_horizontal_kip=20,base_friction_angle_deg=30,available_passive_kip=20,passive_credit_fraction=.5,overturn_vertical_kip=100,overturn_moment_kipft=110,uplift_demand_kip=30,resisting_dead_weight_kip=100,uplift_dead_factor=.6,min_sliding_fs=1.5,min_uplift_fs=1.5)
        self.assertAlmostEqual(a['sliding_fs'],(100/math.sqrt(3)+10)/20)
        self.assertFalse(a['full_contact']);self.assertIsNone(a['q_max_full_contact_ksf']);self.assertEqual(a['uplift_fs'],2)

    async def test_quantity_frustum_and_shared_dewatering(self) -> None:
        a=await self.call('calculate_footing_quantities',width_ft=4,length_ft=6,thickness_ft=1,bearing_depth_ft=6,reinforcement_ratio=.002,working_room_ft=1,slope_start_depth_ft=4,side_slope_hv=1,groundwater_depth_ft=5,dewatering_days_per_ft=3,concrete_rate_per_cy=200,steel_rate_per_lb=1,excavation_rate_per_cy=10,backfill_rate_per_cy=10)
        self.assertAlmostEqual(a['excavation_cy'],(48*2+14*4+4*8/3+4*10*12)/27)
        self.assertAlmostEqual(a['steel_lb'],2*.002*24*490);self.assertEqual(a['dewatering_days'],3)

    async def test_rc_section(self) -> None:
        a=await self.call('check_footing_rc_section',width_ft=8,length_ft=8,loaded_width_ft=2,loaded_length_ft=2,thickness_in=16,effective_depth_in=12,pressure_ksf=4,concrete_psi=4000,steel_yield_psi=60000,phi_shear=.75,phi_flexure=.9,one_way_coefficient=2,punching_coefficient=4,min_gross_steel_ratio=.0018,max_gross_steel_ratio=.03,foundation_kind='interior_column')
        self.assertAlmostEqual(a['punching']['demand_kip'],220)
        self.assertAlmostEqual(a['strips'][0]['one_way_demand_kip_per_ft'],8)
        self.assertAlmostEqual(a['strips'][0]['moment_kipft_per_ft'],18)
        rho=a['required_common_gross_ratio']; As=rho*12*16; Mn=.9*As*60000*(12-As*60000/(2*.85*4000*12))/12000
        self.assertGreaterEqual(Mn+1e-9,18)

    def pads(self):
        def candidate(i,s,c,ok=True):return dict(candidate_id=i,settlement_in=s,cost=c,feasible=ok)
        def scenario(i,improved,c):
            return dict(scenario_id=i,bearing_depth_in=36,improved=improved,fixed_cost=0,units=[dict(unit_id='u1',station_ft=0,candidates=[candidate('cheap',.1,c),candidate('aligned',.9,c+3)]),dict(unit_id='u2',station_ft=10,candidates=[candidate('only',.9,0),candidate('invalid',.1,0,False)])])
        return [dict(pad_id=f'p{i}',scenarios=[scenario('spread',False,100),scenario('improved',True,60)]) for i in range(3)]

    async def test_optimization_coupled_adjacent_and_rigs(self) -> None:
        a=await self.call('optimize_foundation_program',pads=self.pads(),max_angular_distortion=.001,max_total_settlement_in=1,pads_per_rig=2,mobilisation_cost_per_rig=70)
        independent=min(sum(63 if i else 103 for i in x)+math.ceil(sum(x)/2)*70 for x in itertools.product([0,1],repeat=3))
        self.assertEqual(float(a['total_cost']),independent); self.assertEqual(a['rigs_mobilised'],1)
        self.assertEqual(sum(x['improved'] for x in a['pads']),2)
        self.assertTrue(all(x['selected'][0]['candidate_id']=='aligned' for x in a['pads']))

    async def test_optimizer_budget_and_infeasibility(self) -> None:
        common=dict(pads=self.pads(),max_angular_distortion=.001,max_total_settlement_in=1,pads_per_rig=2,mobilisation_cost_per_rig=70)
        a=await self.call('optimize_foundation_program',**common,transition_budget=1);self.assertEqual(a['status'],'budget_exhausted');self.assertFalse(a['optimal'])
        a=await self.call('optimize_foundation_program',**(common|{'max_total_settlement_in':.5}));self.assertEqual(a['status'],'infeasible_supplied_candidates')
