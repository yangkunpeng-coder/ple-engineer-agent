"""Independent synthetic routing and standalone script tests, no evaluator imports."""
import ast
import importlib.util
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from support import RawToolArgs, expect_dict
from test_system import FakeSession
from tool_system.executor import ToolExecutor
from tool_system.loader import load_python_tools
from tool_system.registry import ToolRegistry
from tool_system.types import ToolContext
from tools.bootstrap import TOOL_MODULES


class RoutingTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self) -> None:
        self.session=FakeSession(); registry=ToolRegistry();load_python_tools(registry,TOOL_MODULES)
        self.executor=ToolExecutor(registry,ToolContext(self.session))

    async def call(self, name: str, /, **kwargs: object) -> RawToolArgs:
        result = await self.executor.execute(name, kwargs)
        self.assertTrue(result.ok, result.content)
        return expect_dict(json.loads(result.content))

    async def reject(self, name: str, /, **kwargs: object) -> None:
        result = await self.executor.execute(name, kwargs)
        self.assertFalse(result.ok, result.content)


    def route_args(self) -> RawToolArgs:
        return dict(start=[0,0,0],end=[10,0,0],x_levels_mm=[0,4,6,10],y_levels_mm=[0,3],z_levels_mm=[0,4],
                    obstacles=[dict(id='wall',low=[4,-1,-1],high=[6,1,1])],half_extent_mm=[.5,.5,.5])

    async def test_route_detour_and_determinism(self) -> None:
        args=self.route_args(); r=await self.call('route_rectilinear_3d',**args)
        self.assertEqual(r['status'],'found');self.assertEqual(r['length_mm'],16)
        self.assertEqual(r['vertices_mm'][0],args['start']); self.assertEqual(r['vertices_mm'][-1],args['end'])
        self.assertEqual(r,await self.call('route_rectilinear_3d',**args))
        for a,b in zip(r['vertices_mm'],r['vertices_mm'][1:], strict=False):
            self.assertEqual(sum(x!=y for x,y in zip(a,b, strict=True)),1)
            self.assertTrue(any(max(a[i],b[i])<args['obstacles'][0]['low'][i]-.5 or min(a[i],b[i])>args['obstacles'][0]['high'][i]+.5 for i in range(3)))
        args.update(y_levels_mm=[0]); r=await self.call('route_rectilinear_3d',**args)
        self.assertEqual(r['status'],'found');self.assertEqual(r['length_mm'],18)
        self.assertTrue(any(p[2]==4 for p in r['vertices_mm']))

    async def test_route_limits_and_no_path(self) -> None:
        args=self.route_args();r=await self.call('route_rectilinear_3d',**args,max_box_tests=1)
        self.assertEqual(r['status'],'budget_exhausted');self.assertEqual(r['box_tests'],1);self.assertNotIn('vertices_mm',r)
        r=await self.call('route_rectilinear_3d',**args,max_expansions=1);self.assertEqual(r['status'],'budget_exhausted')
        args.update(y_levels_mm=[0],z_levels_mm=[0]);r=await self.call('route_rectilinear_3d',**args);self.assertEqual(r['status'],'no_path')
        args.update(x_levels_mm=list(range(60)),y_levels_mm=list(range(60)),z_levels_mm=list(range(60)))
        await self.reject('route_rectilinear_3d',**args)

    def segment(self, id: str, service: str, a: list[int], b: list[int], section: tuple[int, int]=(2,2)) -> RawToolArgs:
        return dict(id=id,service=service,start=a,end=b,section_mm=list(section))

    async def test_network_connectivity_union_and_point_distance(self) -> None:
        segs=[self.segment('a','tray',[0,0,10],[5,0,10]),self.segment('b','tray',[5,0,10],[10,0,10]),
              self.segment('c','power',[0,5,10],[10,5,10])]
        args: RawToolArgs = dict(segments=segs,obstacles=[],entries=[dict(service='tray',point=[0,0,10])],
                  rows=[dict(id='row',service='tray',start=[0,2,0],end=[12,2,0],max_across_mm=2,min_fraction=.8)],
                  points=[dict(id='unit',service='tray',point=[8,3,0],max_distance_mm=3)],
                  separations=[dict(service_a='tray',service_b='power',min_gap_mm=3)])
        r=await self.call('check_rectilinear_network_3d',**args);self.assertTrue(r['passed']);self.assertEqual(r['services']['tray']['components'],1)
        self.assertAlmostEqual(r['row_coverage'][0]['fraction'],10/12);self.assertEqual(r['point_distances'][0]['distance_mm'],3)
        args['points'][0]['plan_only']=False; args['segments'][1]['start']=[6,0,10];args['separations'][0]['min_gap_mm']=4
        r=await self.call('check_rectilinear_network_3d',**args); self.assertFalse(r['passed'])
        self.assertEqual({v['rule'] for v in r['violations']},{'disconnected','row_coverage','point_unserved','separation'})

    async def test_network_clashes_and_touching(self) -> None:
        segs=[self.segment('a','a',[0,0,0],[10,0,0]),self.segment('b','b',[5,-5,0],[5,5,0])]
        args: RawToolArgs = dict(segments=segs,obstacles=[dict(id='o',low=[2,-.5,-.5],high=[4,.5,.5])])
        r=await self.call('check_rectilinear_network_3d',**args);self.assertEqual({v['rule'] for v in r['violations']},{'segment_clash','obstacle_clash'})
        args['segments'][1]['start'][2]=2;args['segments'][1]['end'][2]=2;args['obstacles']=[]
        r=await self.call('check_rectilinear_network_3d',**args);self.assertTrue(r['passed'])
        args['segments'][1]['end'][0]=6;await self.reject('check_rectilinear_network_3d',**args)

    def elements(self) -> list[RawToolArgs]:
        return [dict(id='rack',ifc_class='IfcFurniture',name="Rack 'A'",object_type='Rack',predefined_type='USERDEFINED',
                     base_center_mm=[1000,2000,100],depth_mm=2000,rectangle_mm=[600,1200],rotation_deg=90,
                     property_sets={'Pset_Example':{'Count':3,'Ready':True,'Length':1.2,'Note':'中文'}}),
                dict(id='pipe',ifc_class='IfcPipeSegment',name='Pipe',predefined_type='RIGIDSEGMENT',axis='+X',
                     base_center_mm=[0,0,3000],depth_mm=4000,radius_mm=50)]

    async def test_script_embedded_data_and_json_input(self) -> None:
        args: RawToolArgs = dict(path='solution.py',project='Example',elements=self.elements(),storey_elevation_mm=100)
        r=await self.call('write_ifc_extrusion_script',**args); self.assertEqual(r['elements'],2)
        source=self.session.files['solution.py']; tree=ast.parse(source)
        data_node=next(n for n in tree.body if isinstance(n,ast.Assign) and isinstance(n.targets[0],ast.Name) and n.targets[0].id=='DATA')
        assert isinstance(data_node.value, ast.Call)
        data=json.loads(ast.literal_eval(data_node.value.args[0])); self.assertEqual(data['elements'][0]['property_sets']['Pset_Example']['Note'],'中文')
        self.assertEqual(data['elements'][1]['axis'],'+X');self.assertIn(b'express_rules=True',source)
        self.assertNotIn(b'tool_system',source);self.assertNotIn(b'from tools',source)
        self.session.files['elements.json']=json.dumps(self.elements()).encode()
        del args['elements'];args['elements_json_path']='elements.json'
        await self.call('write_ifc_extrusion_script',**args);self.assertEqual(source,self.session.files['solution.py'])
        self.session.files['elements.json']=b'[]';await self.reject('write_ifc_extrusion_script',**args)
        self.assertEqual(source,self.session.files['solution.py'])

    async def test_script_invalid_profiles_and_names(self) -> None:
        els=self.elements();els[0]['radius_mm']=10
        await self.reject('write_ifc_extrusion_script',path='bad.py',project='x',elements=els)
        self.assertNotIn('bad.py',self.session.files)
        els=self.elements();els[0]['object_type']=None
        await self.reject('write_ifc_extrusion_script',path='bad.py',project='x',elements=els)

    @unittest.skipUnless(importlib.util.find_spec('ifcopenshell'),'Optional native IFC runtime not installed')
    async def test_generated_script_native_ifc(self) -> None:
        import ifcopenshell
        import ifcopenshell.geom
        await self.call('write_ifc_extrusion_script',path='solution.py',project='Example',elements=self.elements(),storey_elevation_mm=100)
        with tempfile.TemporaryDirectory() as tmp:
            script=Path(tmp)/'solution.py';script.write_bytes(self.session.files['solution.py']);model_path=Path(tmp)/'model.ifc'
            run=subprocess.run([sys.executable,str(script),str(model_path)],capture_output=True,text=True,timeout=120)
            self.assertEqual(run.returncode,0,run.stderr)
            model=ifcopenshell.open(str(model_path));self.assertEqual(model.schema,'IFC4')
            rack=model.by_type('IfcFurniture')[0];self.assertEqual(rack.ObjectType,'Rack')
            settings=ifcopenshell.geom.settings();settings.set(settings.USE_WORLD_COORDS,True)
            shape=ifcopenshell.geom.create_shape(settings,rack);verts=shape.geometry.verts
            self.assertAlmostEqual(max(verts[0::3])-min(verts[0::3]),1.2,places=5)
            self.assertAlmostEqual(max(verts[1::3])-min(verts[1::3]),.6,places=5)
            self.assertAlmostEqual(min(verts[2::3]),.1,places=5)
