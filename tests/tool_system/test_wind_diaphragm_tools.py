from support import SessionStub, expect_dict
import json
import unittest
import numpy as np
from tool_system.types import ToolContext, ToolResult
from tools.engineering.structured_diaphragm import StructuredInput, _solve, _factor_solve, solve_structured_diaphragm
from tools.engineering.wind_wall import Panel,PanelRules,WindInput,_wind,_piers,calculate_wind_patch_transfer,check_independent_wall_panels
from tools.cad_bim.ifc_properties import _properties,read_ifc_property_sets

class Session(SessionStub):
    def __init__(self) -> None:self.files={}
    async def read_file(self, p: str, /) -> bytes:return self.files[p]
    async def write_file(self, p: str, s: bytes | str, /) -> int:self.files[p]=s.encode() if isinstance(s, str) else s;return len(self.files[p])


def benchmark():
    # Public DIAPH-MT VE-1 verification example, strength-level loads.
    w,h=100,60;outline=[(0,0),(w,0),(w,h),(0,h)]
    walls=[dict(id=id,start_ft=a,end_ft=b,inward_normal=n) for id,a,b,n in [('S',(0,0),(w,0),(0,1)),('N',(0,h),(w,h),(0,-1)),('W',(0,0),(0,h),(1,0)),('E',(w,0),(w,h),(-1,0))]]
    bars=[dict(id=l['id'],start_ft=l['start_ft'],end_ft=l['end_ft'],ea_kip=87000) for l in walls]
    piers=[dict(id=f'{l}{i}',line=l,station_ft=s,stiffness_kip_per_in=500) for l,ss in [('S',[12.5,37.5,62.5,87.5]),('N',[12.5,37.5,62.5,87.5]),('W',[15,45]),('E',[15,45])] for i,s in enumerate(ss)]
    return StructuredInput.model_validate(dict(outline_ft=outline,mesh_size_ft=5,axial_x_kip_per_ft=2900,axial_y_kip_per_ft=13920,zones=[dict(id='D',polygon_ft=outline,g_prime_kip_per_in=30)],walls=walls,bars=bars,piers=piers,cases=[dict(id='VE',line_loads_kip_per_ft={'S':.5,'N':.3,'W':0,'E':0})]))


def wind():
    return WindInput.model_validate(dict(lines=[dict(id='S',length_ft=10,inward_normal=(0,1))],panels=[dict(id='P1',line='S',s0_ft=0,s1_ft=10,thickness_in=8,top_z_ft=30)],bands=[dict(id='B',lower_ft=0,upper_ft=20)],roof_height_ft=20,wind_speed_mph=100,kzt=1,kd=1,ke=1,kz_coefficient=1,kz_gradient_height_ft=20,kz_exponent=1,kz_min_height_ft=1,load_factor=.6,cases=[dict(id='base',azimuth_deg=180),dict(id='torque',azimuth_deg=180,pressure_factor=.75,eccentricity_fraction=.15,perpendicular_width_ft=10)]))


class WindTests(unittest.IsolatedAsyncioTestCase):
    def test_banded_solver_against_dense(self) -> None:
        rng=np.random.default_rng(12)
        for n,bw in [(12,1),(35,4),(70,9)]:
            L=np.tril(rng.normal(size=(n,n)));L[np.tril_indices(n,-bw-1)]=0;np.fill_diagonal(L,5)
            K=L@L.T;band=np.zeros((n,bw+1))
            for d in range(bw+1):band[:n-d,d]=np.diag(K,d)
            F=rng.normal(size=(n,3));np.testing.assert_allclose(_factor_solve(band,F),np.linalg.solve(K,F),rtol=1e-10,atol=1e-10)
        with self.assertRaises(ValueError):_factor_solve(np.zeros((2,2)),np.ones((2,1)))

    async def test_public_ve1(self) -> None:
        m=benchmark();r=_solve(m);c=r['cases'][0]
        self.assertEqual((r['element_count'],r['node_count']),(240,273));self.assertAlmostEqual(c['applied_force_kip'][1],20)
        self.assertAlmostEqual(c['wall_reactions_kip']['W'],10,places=2);self.assertAlmostEqual(c['wall_reactions_kip']['E'],10,places=2)
        self.assertAlmostEqual(c['max_unit_shear_plf'],185.2,places=1);self.assertAlmostEqual(max(v['max_abs_force_kip'] for v in c['chords']),2.57,places=2);self.assertAlmostEqual(c['max_abs_displacement_in'][1],.1669,places=4)
        self.assertLess(c['relative_residual'],1e-10);self.assertAlmostEqual(c['relative_displacement_in'][1],c['max_abs_displacement_in'][1]-.01,places=9)
        s=Session();s.files['model']=m.model_dump_json().encode();result=expect_dict(await solve_structured_diaphragm('model','out',ToolContext(s)));self.assertEqual(result['dof_count'],546);self.assertIn('stations',json.loads(s.files['out'])['cases'][0])

    def test_torsion_opening_and_recovery(self) -> None:
        m=benchmark();c=m.cases[0];m=m.model_copy(update={'openings_ft':[[(40,20),(60,20),(60,40),(40,40)]],'cases':[c.model_copy(update={'id':'positive','torque_kip_ft':60}),c.model_copy(update={'id':'negative','torque_kip_ft':-60})]});r=_solve(m)
        self.assertEqual(r['element_count'],224);self.assertEqual(r['area_ft2'],5600)
        for c,t in zip(r['cases'],[60,-60], strict=True):
            np.testing.assert_allclose(c['applied_force_kip'],c['reaction_force_kip'],atol=1e-9);self.assertAlmostEqual(c['applied_moment_kip_ft'],t,places=8);self.assertAlmostEqual(c['reaction_moment_kip_ft'],t,places=8);self.assertEqual(len(c['stations']),12)
        self.assertAlmostEqual(r['cases'][0]['wall_reactions_kip']['W'],r['cases'][1]['wall_reactions_kip']['E'],places=8)
        bad=m.model_copy(update={'piers':m.piers[:8]})
        with self.assertRaises(ValueError):_solve(bad)
        with self.assertRaises(ValueError):_solve(m.model_copy(update={'mesh_size_ft':3}))

    async def test_wind_transfer_and_missing_coefficients(self) -> None:
        m=wind();raw=b'patch_id,azimuth_deg,cp\nP1-B,180,1\nP1-P,180,2\n';r=_wind(m,raw);self.assertAlmostEqual(r['qh_psf_strength'],25.6)
        c=r['cases'][0];patch=c['patches'];self.assertAlmostEqual(patch[0]['roof_kip'],25.6*200/1000*.5*.6);self.assertAlmostEqual(patch[1]['pressure_psf_strength'],76.8);self.assertAlmostEqual(patch[1]['roof_kip'],76.8*100/1000*1.25*.6);self.assertLess(patch[1]['base_kip'],0)
        self.assertAlmostEqual(r['cases'][1]['torque_kip_ft'],c['resultant_kip'][1]*.75*.15*10);self.assertAlmostEqual(c['resultant_kip'][1],10*c['line_loads_kip_per_ft']['S'])
        s=Session();s.files['csv']=raw;result=expect_dict(await calculate_wind_patch_transfer(m,'csv','out',ToolContext(s)));self.assertEqual(result['case_count'],2)
        s.files['bad']=raw.split(b'P1-P')[0];self.assertIsInstance(await calculate_wind_patch_transfer(m,'bad','badout',ToolContext(s)),ToolResult);self.assertNotIn('badout',s.files)
        with self.assertRaises(ValueError):_wind(m,raw+b'P1-B,180,1\n')

    async def test_independent_panel_geometry_and_connections(self) -> None:
        p=Panel(id='A',line='S',s0_ft=0,s1_ft=12,thickness_in=8,top_z_ft=30,openings_ft=[(1,5),(8,10)])
        r=PanelRules(roof_height_ft=20,concrete_e_ksi=4000,concrete_g_ksi=1600,shear_flexibility_factor=1.2,min_leg_width_ft=2,weight_pcf=150,dead_factor=.6,embed_capacity_kip=4,max_embed_spacing_ft=8,min_embeds=2,base_capacity_kip_per_ft=2,tiedown_capacity_kip=88,embed_cost=100,tiedown_cost=1000,max_drift_in=1)
        pp,ignored=_piers([p],r);self.assertEqual(len(pp),2);self.assertEqual(len(ignored),1);self.assertEqual(pp[0]['station_ft'],6.5)
        k=1/(240**3/(3*4000*8*36**3/12)+1.2*240/(1600*8*36));self.assertAlmostEqual(pp[0]['stiffness_kip_per_in'],k)
        s=Session();d=[dict(id=x['id'],line=x['line'],reaction_kip=f,displacement_in=f/x['stiffness_kip_per_in']) for x,f in zip(pp,[15,-5], strict=True)];s.files['demands']=json.dumps(dict(cases=[dict(piers=d)])).encode()
        out=expect_dict(await check_independent_wall_panels([p],r,'out',ToolContext(s),'demands'));self.assertEqual(out['pier_count'],2);row=json.loads(s.files['out'])['panel_checks'][0];self.assertEqual(row['shear_kip'],10);self.assertEqual(row['gross_weight_kip'],36);self.assertEqual(row['embeds'],3);self.assertTrue(row['tiedown']);self.assertEqual(row['cost_usd'],1300)
        s.files['bad']=json.dumps(dict(cases=[dict(piers=d[:-1])])).encode();self.assertIsInstance(await check_independent_wall_panels([p],r,'badout',ToolContext(s),'bad'),ToolResult)

    async def test_ifc_direct_properties(self) -> None:
        raw=b"""ISO-10303-21;HEADER;FILE_SCHEMA(('IFC4'));ENDSEC;DATA;
#1=IFCWALL('id',$,'Panel, A',$);
#2=IFCOPENINGELEMENT('id2',$,'Opening',$);
#3=IFCPROPERTYSINGLEVALUE('Length',$,IFCLENGTHMEASURE(123.5),#10);
#4=IFCPROPERTYSINGLEVALUE('Mark',$,IFCLABEL('a''b,c'),$);
#5=IFCPROPERTYSET('ps',$,'PanelSet',$,(#3,#4));
#6=IFCRELDEFINESBYPROPERTIES('rel',$,$,$,(#1,#2),#5);
#7=IFCRELVOIDSELEMENT('v',$,$,$,#1,#2);
ENDSEC;END-ISO-10303-21;"""
        r=_properties(raw,['PanelSet'],['ifcopeningelement']);self.assertEqual(len(r['rows']),1);row=r['rows'][0];self.assertEqual(row['voids_element_ids'],[1]);self.assertEqual(row['properties'][0]['value'],123.5);self.assertEqual(row['properties'][0]['unit_reference_raw'],'#10');self.assertEqual(row['properties'][1]['value'],"a'b,c")
        s=Session();s.files['ifc']=raw;out=expect_dict(await read_ifc_property_sets('ifc','out',ToolContext(s)));self.assertEqual(out['row_count'],2);self.assertEqual(json.loads(s.files['out'])['rows'][0]['object_name'],'Panel, A')
