from support import SessionStub, expect_dict
import json
import math
import unittest
import numpy as np
from tool_system.types import ToolContext, ToolResult
from tools.engineering.wall_segments import WallPanel,WallSegment,condense_precast_wall_segments
from tools.engineering.membrane import MembraneInput,MembraneCell,MembraneSpring,MembraneCase,NodalMass,NodalLoad,_membrane,analyze_membrane_diaphragm
from tools.engineering.flexible_beam import PointForce,LineForce,BeamSection,calculate_flexible_diaphragm_beam
from tools.cad_bim.point_cloud import SurveyTarget,ScanSlice,_register,register_ply_survey

class Session(SessionStub):
    def __init__(self) -> None:self.files={}
    async def read_file(self, p: str, /) -> bytes:return self.files[p]
    async def write_file(self, p: str, s: bytes | str, /) -> int:self.files[p]=s.encode() if isinstance(s, str) else s;return len(self.files[p])


def membrane():
    return MembraneInput(x_ft=[0,10,20],y_ft=[0,10,20],cells=[MembraneCell(i=i,j=j,zone='Z',shear_kip_per_in=20,axial_kip_per_in=2000) for i in range(2) for j in range(2)],springs=[MembraneSpring(id=f'{a}{i}{j}',group=f'{a}{j if a=="X" else i}',axis=a,node=(i,j),stiffness_kip_per_in=100) for a in ('X','Y') for i in range(3) for j in range(3) if (j in (0,2) if a=='X' else i in (0,2))],cases=[MembraneCase(id='positive',masses=[NodalMass(node=(i,j),weight_kip=1) for i in range(3) for j in range(3)],mass_coefficient=2,torque_kip_ft=18)])

class SeismicTests(unittest.IsolatedAsyncioTestCase):
    def test_public_wall_benchmark(self) -> None:
        p=[WallPanel(id=str(i),length_ft=10) for i in range(4)];s=WallSegment(id='test',panels=p,joint_stiffness_kip_per_in=[960]*3);e=57*math.sqrt(6000)
        r=expect_dict(condense_precast_wall_segments([s],28,8,e,e/2.4,.5,5/6,.8))['segments'][0]
        self.assertAlmostEqual(r['stiffness_kip_per_in'],1279.4,places=1)
        self.assertAlmostEqual(r['joint_shear_per_kip'][0],.2630,places=4);self.assertAlmostEqual(r['joint_shear_per_kip'][1],.2527,places=4)
        self.assertAlmostEqual(r['panels'][0]['base_moment_kip_in_per_kip'],88.91,places=2);self.assertAlmostEqual(abs(r['panels'][0]['axial_per_kip']),.2630,places=4)
        self.assertAlmostEqual(sum(p['shear_per_kip'] for p in r['panels']),1)
        s=s.model_copy(update={'joint_stiffness_kip_per_in':[0]*3});r=expect_dict(condense_precast_wall_segments([s],28,8,e,e/2.4,.5,5/6,.8))['segments'][0]
        self.assertAlmostEqual(r['stiffness_kip_per_in'],769.2,places=1)
        self.assertIsInstance(condense_precast_wall_segments([s.model_copy(update={'joint_stiffness_kip_per_in':[]})],28,8,e,e/2.4,.5,5/6,.8),ToolResult)

    def test_membrane_torsion_equilibrium(self) -> None:
        m=membrane();m=m.model_copy(update={'cases':[m.cases[0],m.cases[0].model_copy(update={'id':'negative','torque_kip_ft':-18})]});r=_membrane(m)
        for mode in r['modes'].values():
            for c,torque in zip(mode,[18,-18], strict=True):
                self.assertLess(c['relative_residual'],1e-5)
                reactions={s['id']:s['reaction_kip'] for s in c['springs']}
                self.assertAlmostEqual(sum(reactions[s.id] for s in m.springs if s.axis=='X'),18,places=4)
                self.assertAlmostEqual(sum(reactions[s.id] for s in m.springs if s.axis=='Y'),0,places=4)
                self.assertAlmostEqual(sum(reactions[s.id]*(-(m.y_ft[s.node[1]]-10) if s.axis=='X' else m.x_ft[s.node[0]]-10) for s in m.springs),torque,places=4)
            self.assertAlmostEqual(mode[0]['group_reaction_kip']['X0'],mode[1]['group_reaction_kip']['X2'],places=4)
        self.assertGreater(r['modes']['semi_rigid'][0]['zone_section_mean_max_plf']['Z'],0)

    async def test_membrane_uniaxial_and_output(self) -> None:
        # One 10 ft square, uniform axial traction, fixed left through finite springs; exact extension = F/A'.
        m=MembraneInput(x_ft=[0,10],y_ft=[0,10],cells=[MembraneCell(i=0,j=0,zone='Z',axial_kip_per_in=2000,shear_kip_per_in=20)],springs=[MembraneSpring(id=f'{a}{j}',group=a,axis=a,node=(0,j),stiffness_kip_per_in=100) for a in ('X','Y') for j in range(2)],cases=[MembraneCase(id='c',loads=[NodalLoad(node=(1,j),fx_kip=10) for j in range(2)])]);r=_membrane(m);c=r['modes']['semi_rigid'][0];d=dict(zip(r['nodes'],c['displacements_in'], strict=True));self.assertAlmostEqual(d[(1,0)][0]-d[(0,0)][0],.01,places=9);self.assertAlmostEqual(c['group_reaction_kip']['X'],20);self.assertAlmostEqual(c['zone_section_mean_max_plf']['Z'],0,places=7)
        s=Session();out=expect_dict(await analyze_membrane_diaphragm(m,'out',ToolContext(s)));self.assertEqual(out['dof_count'],8);self.assertIn('rigid',json.loads(s.files['out'])['modes'])
        bad=m.model_copy(update={'cases':[MembraneCase(id='bad',loads=[NodalLoad(node=(2,2),fx_kip=1)])]});self.assertIsInstance(await analyze_membrane_diaphragm(bad,'bad',ToolContext(s)),ToolResult);self.assertNotIn('bad',s.files)

    def test_flexible_beam(self) -> None:
        r=expect_dict(calculate_flexible_diaphragm_beam(20,[],[LineForce(start_ft=0,end_ft=20,force_kip_per_ft=2)],[BeamSection(id='end',x_ft=0,net_depth_ft=10),BeamSection(id='mid',x_ft=10,net_depth_ft=10)]));self.assertEqual(r['left_reaction_kip'],20);self.assertEqual(r['sections'][0]['shear_flow_plf'],2000);self.assertEqual(r['sections'][1]['chord_force_kip'],10)
        r=expect_dict(calculate_flexible_diaphragm_beam(20,[PointForce(x_ft=5,force_kip=20)],[],[BeamSection(id='cut',x_ft=5,net_depth_ft=10)]));self.assertEqual(r['left_reaction_kip'],15);self.assertEqual(r['sections'][0]['shear_right_kip'],-5)

    async def test_scan_registration_and_slice(self) -> None:
        target=np.array([[0,0,0],[10,0,0],[3,6,1],[8,2,4]],float);t=[SurveyTarget(id=str(i),xyz_ft=tuple(p)) for i,p in enumerate(target)]
        angle=.3;rot=np.array([[math.cos(angle),-math.sin(angle),0],[math.sin(angle),math.cos(angle),0],[0,0,1]]);trans=np.array([5,-3,2]);points=[]
        for p in target:
            for dx in [-.1,0,.1]:points.append([*((p+np.array([dx,0,0])-trans)@rot.T),255])
        points.append([*((np.array([2,0,1])-trans)@rot.T),10]);a=np.array(points,dtype='<f4');header=f'ply\nformat binary_little_endian 1.0\nelement vertex {len(a)}\nproperty float x\nproperty float y\nproperty float z\nproperty float intensity\nend_header\n'.encode();data=header+a.tobytes();sl=[ScanSlice(id='wall',fixed_axis='Y',fixed_ft=0,half_width_ft=.2,z_min_ft=.5,z_max_ft=1.5,along_min_ft=0,along_max_ft=10,bin_ft=1)]
        r=_register(data,t,240,.5,.01,sl);self.assertLess(r['target_rms_ft'],1e-6);self.assertEqual(r['slices'][0]['selected_points'],1);np.testing.assert_allclose(r['rotation_row_vector'],rot,atol=1e-6)
        s=Session();s.files['ply']=data;out=expect_dict(await register_ply_survey('ply',t,240,.5,.01,'out',ToolContext(s),sl));self.assertEqual(out['vertex_count'],13)
        s.files['bad']=data[:-1];self.assertIsInstance(await register_ply_survey('bad',t,240,.5,.01,'badout',ToolContext(s)),ToolResult);self.assertNotIn('badout',s.files)
