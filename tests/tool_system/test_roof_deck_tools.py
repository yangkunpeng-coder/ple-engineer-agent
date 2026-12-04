from support import SessionStub, expect_dict
import io
import json
import unittest
from ezdxf.filemanagement import read
from tool_system.types import ToolContext, ToolResult
from tool_system.schema import build_spec
from tools.engineering.roof_deck import RoofLoads, Obstruction, DeckDemand, DeckOption, _roof_loads, map_roof_load_cells, screen_roof_deck_options
from tools.engineering.diaphragm import DiaphragmModel, Frame, Case, _solve, analyze_shear_diaphragm
from tools.engineering.deck_zones import Zone, Gage, ZoneRules, Framing, _audit, audit_roof_deck_zones

class Session(SessionStub):
    def __init__(self) -> None:self.files={}
    async def read_file(self, p: str, /) -> bytes:return self.files[p]
    async def write_file(self, p: str, s: bytes | str, /) -> int:self.files[p]=s.encode() if isinstance(s, str) else s;return len(self.files[p])

def roof(**kwargs):
    return RoofLoads.model_validate(dict(width_ft=60,length_ft=48,cell_x_ft=6,cell_y_ft=6,ground_snow_psf=50,exposure_factor=1,thermal_factor=1,snow_importance=1,obstruction_clear_threshold_ft=2,parapet_height_ft=4,roof_live_psf=20,wind_speed_mph=100,roof_height_ft=20,kz=1,kzt=1,kd=1,ke=1,gcpi_positive=.2,uplift_external_magnitudes=(3,2,1,.5),seismic_dead_psf=20,seismic_snow_threshold_psf=30,seismic_snow_fraction=.2,sds=.4,seismic_importance=1.25,response_factor=3,overlap_rule='max')|kwargs)

def diaphragm(**kwargs):
    return DiaphragmModel.model_validate(dict(x_ft=[0,10,20],y_ft=[0,10,20],panels=[[10.,10.],[10.,10.]],axial_ea_x_kip=10000,axial_ea_y_kip=10000,perimeter_ea_kip=5000,frames=[Frame(id='x0',axis='X',start=(0,0),end=(2,0),stiffness_kip_per_in=100),Frame(id='x1',axis='X',start=(0,2),end=(2,2),stiffness_kip_per_in=100),Frame(id='y0',axis='Y',start=(0,0),end=(0,2),stiffness_kip_per_in=100),Frame(id='y1',axis='Y',start=(2,0),end=(2,2),stiffness_kip_per_in=100)],cases=[Case(id='c',axis='X',force_kip=20,entry='area',chord_axis='Y',collector_reach_ft=10)],regularization_kip_per_in=1e-5,max_artificial_fraction=.02,deflection_limit_in=2,chord_capacity_kip=30,collector_capacity_kip=30)|kwargs)

def rules(**kwargs):
    return ZoneRules.model_validate(dict(max_zones=3,max_rectangles=6,max_gages=2,max_patterns=3,allowed_support_counts=[4,7],allowed_sidelap_counts=[2,3],boundary_support_min=7,boundary_sidelap_min=3,cover_width_ft=3,span_ft=6,lead_time_limit_weeks=9,gages=[Gage(id='20',cost_per_sf=3,lead_weeks=3,allowed_sidelap_types=['screw','BP']),Gage(id='18',cost_per_sf=4,lead_weeks=10,allowed_sidelap_types=['screw'])],support_cost_each=1,sidelap_cost_each={'screw':2,'BP':1},zone_setup_cost=100,rectangle_setup_cost=20,gage_setup_cost=30,pattern_setup_cost=40)|kwargs)

def zone(r,id='Z',**kwargs):
    return Zone.model_validate(dict(id=id,rect_ft=r,gage='20',support_count=7,sidelap_type='screw',sidelap_count=3)|kwargs)

class RoofDeckTests(unittest.IsolatedAsyncioTestCase):
    async def test_roof_basis_and_cells(self) -> None:
        m=roof(openings_ft=[(6.5,6.5,12.5,12.5)],parapet_insets_ft=(.5,.5,.5,.5),obstructions=[Obstruction(id='tall',rect_ft=(18,18,30,30),height_ft=10,group='eq'),Obstruction(id='short',rect_ft=(42,18,48,24),height_ft=2,group='eq')]);r=_roof_loads(m)
        self.assertAlmostEqual(r['basis']['flat_snow_psf'],35)
        self.assertAlmostEqual(r['basis']['snow_density_pcf'],20.5)
        self.assertAlmostEqual(r['basis']['seismic_weight_psf'],27)
        self.assertAlmostEqual(r['basis']['diaphragm_force_kip'],.5/3*27*60*48/1000)
        self.assertEqual(len(r['cells']),76)
        self.assertEqual(len([d for d in r['drifts'] if d['id']=='tall']),8)
        self.assertFalse(any(d['id']=='short' for d in r['drifts']))
        north=next(d for d in r['drifts'] if d['id']=='parapet' and d['face']=='N');self.assertEqual(north['band_from_ft'],47.5);self.assertLess(north['band_to_ft'],47.5)
        d=next(d for d in r['drifts'] if d['id']=='tall' and d['face']=='W' and d['wind_from']=='W')
        cell=next(c for c in r['cells'] if (c['i'],c['j'])==(2,3))
        self.assertGreaterEqual(cell['snow_psf_by_group']['eq'],35+d['peak_psf']-1e-9)
        self.assertEqual(r['cells'][0]['wind_zone'],'corner');self.assertAlmostEqual(r['cells'][0]['gross_uplift_psf'],.00256*100**2*3.2)
        s=Session();result=expect_dict(await map_roof_load_cells(m,'loads.json',ToolContext(s)));self.assertEqual(result['active_cells'],76);self.assertEqual(json.loads(s.files['loads.json'])['nx'],10)
        self.assertIsInstance(await map_roof_load_cells(roof(cell_x_ft=7),'bad',ToolContext(s)),ToolResult);self.assertNotIn('bad',s.files)

    def test_deck_capacity_and_cost(self) -> None:
        d=DeckDemand(span_ft=6,cover_width_ft=3,collateral_dead_psf=10,roofing_dead_psf=4,roof_live_psf=20,snow_psf=60,gross_uplift_psf=70,shear_plf=200,fy_ksi=40,fu_ksi=55,e_ksi=29500,bending_safety_factor=1.67,end_reaction_coefficient=.5,deflection_span_ratio=240,fastener_head_in=.216,tension_phi=.5,shear_phi=.7,resisting_dead_factor=.9,min_support_count=7,min_sidelap_count=3)
        o=DeckOption(id='ok',gage='20',weight_psf=1.9,thickness_in=.0358,inertia_in4_per_ft=.208,negative_section_in3_per_ft=.235,end_reaction_allow_lb_per_ft=1520,support_count=7,sidelap_type='screw',sidelap_count=3,nominal_shear_plf=836,shear_stiffness_kip_per_in=20.8,connector_permitted=True,material_cost_per_sf=3.48,support_cost_each=1.35,sidelap_cost_each=1.15)
        r=expect_dict(screen_roof_deck_options(d,[o,o.model_copy(update={'id':'bad','support_count':4,'connector_permitted':False})]));a=r['results'][0]
        self.assertEqual(a['id'],'ok');self.assertTrue(a['local_checks_pass']);self.assertEqual(r['local_pass_count'],1)
        self.assertAlmostEqual(a['gravity_capacity_psf'],1000*(40/1.67)*.235/(6**2*12/10));self.assertAlmostEqual(a['deflection_in'],.0069*(60/12)*72**4/(29500*1000*.208))
        self.assertAlmostEqual(a['uplift_capacity_psf'],.5*.85*.216*.0358*55000*7/18);self.assertAlmostEqual(a['estimated_cost_per_sf'],3.48+(7*1.35+3*1.15)/18)
        self.assertIn('minimum_attachment',r['results'][1]['failed'])
        self.assertIsNone(a['erection_deflection_in'])

    async def test_symmetric_equilibrium_and_stiffness(self) -> None:
        m=diaphragm();r=_solve(m)['cases'][0];a=r['summary']
        self.assertTrue(a['load_path_pass']);self.assertAlmostEqual(sum(f['reaction_kip'] for f in r['frames'] if f['axis']=='X'),20,places=3)
        self.assertAlmostEqual(r['frames'][0]['reaction_kip'],r['frames'][1]['reaction_kip'],places=8)
        self.assertGreater(a['max_shear_plf'],0);self.assertLess(a['equilibrium_relative_residual'],1e-9)
        # Constant shear strip energy must use harmonic, not arithmetic, mean.
        series=diaphragm(panels=[[[5.,20.],[5.,20.]],[[5.,20.],[5.,20.]]]);p=_solve(series)['cases'][0]
        self.assertAlmostEqual(p['panels'][0]['effective_g_kip_per_in'],8.)
        self.assertGreater(p['summary']['max_directional_deflection_in'],a['max_directional_deflection_in'])
        s=Session();rr=expect_dict(await analyze_shear_diaphragm(m,'res.json',ToolContext(s)));self.assertEqual(rr['dof_count'],18);self.assertIn('res.json',s.files)

    def test_torsion_and_missing_load_path(self) -> None:
        m=diaphragm();c=m.cases[0];m=m.model_copy(update={'cases':[c.model_copy(update={'id':'pos','eccentricity_ft':2}),c.model_copy(update={'id':'neg','eccentricity_ft':-2})]});r=_solve(m)['cases']
        self.assertAlmostEqual(r[0]['frames'][0]['reaction_kip'],r[1]['frames'][1]['reaction_kip'],places=7)
        self.assertGreater(r[0]['frames'][0]['reaction_kip'],r[0]['frames'][1]['reaction_kip'])
        a=_solve(diaphragm(panels=[[0.,0.],[0.,0.]],axial_ea_x_kip=0,axial_ea_y_kip=0,perimeter_ea_kip=0))['cases'][0]['summary']
        self.assertFalse(a['load_path_pass']);self.assertFalse(a['deflection_pass']);self.assertIsNone(a['classification'])
        with self.assertRaises(ValueError):_solve(diaphragm(x_ft=[0,0,20]))

    async def test_zone_audit_bom_and_dxf(self) -> None:
        m=roof(width_ft=18,length_ft=18,openings_ft=[(6,6,12,12)]);r=_roof_loads(m)
        zs=[zone((0,0,18,6)),zone((0,12,18,18)),zone((0,6,6,12)),zone((12,6,18,12))]
        a=_audit(r,zs,rules());self.assertTrue(a['zoning_procurement_pass']);self.assertEqual(a['zone_count'],1);self.assertEqual(a['rectangle_count'],4);self.assertEqual(a['bom']['area_sf_by_gage'],{'20':288});self.assertEqual(a['bom']['support_fasteners'],112);self.assertEqual(a['bom']['sidelap_connectors'],48);self.assertEqual(a['cost']['total'],288*3+112+48*2+100+4*20+30+40)
        s=Session();s.files['map']=json.dumps(r).encode();a=await audit_roof_deck_zones('map',zs,rules(),ToolContext(s),'plan.dxf',Framing(x_ft=[0,6,12,18],y_ft=[0,18]))
        d=read(io.StringIO(s.files['plan.dxf'].decode()));self.assertEqual(d.units,2);self.assertEqual(len(d.modelspace().query('LWPOLYLINE[layer=="S-DECK-ZONE"]')),4);self.assertEqual(len(d.modelspace().query('TEXT[layer=="S-DECK-TEXT"]')),1);self.assertEqual(len(d.modelspace().query('LWPOLYLINE[layer=="S-OPENING"]')),1)
        bad=expect_dict(await audit_roof_deck_zones('map',[zone((0,0,18,18))],rules(),ToolContext(s),'bad.dxf',Framing(x_ft=[0,18],y_ft=[0,18])));self.assertFalse(bad['geometry_pass']);self.assertEqual(bad['opening_cell_assignments'],1);self.assertNotIn('bad.dxf',s.files)

    def test_zone_boundary_and_procurement(self) -> None:
        r=_roof_loads(roof(width_ft=18,length_ft=18));zs=[zone((0,0,18,18),gage='18',support_count=4,sidelap_type='BP',sidelap_count=2)]
        a=_audit(r,zs,rules());self.assertTrue(a['geometry_pass']);self.assertFalse(a['zoning_procurement_pass']);self.assertEqual(set(a['invalid_zones'][0]['reasons']),{'incompatible_connector','lead_time','boundary_attachment'})
        self.assertFalse(_audit(r,[zone((0,0,12,18)),zone((6,0,18,18),'B')],rules())['geometry_pass'])
        self.assertFalse(_audit(r,[zone((0,0,12,18))],rules())['geometry_pass'])
        with self.assertRaises(ValueError):_audit(r,[zone((0,0,7,18))],rules())

    def test_schema_and_bounded_output(self) -> None:
        for f in (map_roof_load_cells,screen_roof_deck_options,analyze_shear_diaphragm,audit_roof_deck_zones):self.assertTrue(build_spec(f).input_schema)
        m=diaphragm();cs=[m.cases[0].model_copy(update={'id':str(i)}) for i in range(24)];rr=_solve(m.model_copy(update={'cases':cs}));self.assertLess(len(json.dumps([v['summary'] for v in rr['cases']])),18000)
