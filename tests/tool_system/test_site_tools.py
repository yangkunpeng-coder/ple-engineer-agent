"""Public-input-independent tests for site geometry and IFC4 STEP generation."""
from support import SessionStub
import importlib.util
from support import RawToolArgs
import json
import math
import re
import unittest

from shapely.geometry import Polygon, LineString
from tool_system.executor import ToolExecutor
from tool_system.loader import load_python_tools
from tool_system.registry import ToolRegistry
from tool_system.types import ToolContext
from tools.bootstrap import TOOL_MODULES


def rectangle(x1,y1,x2,y2):
    return [[x1,y1],[x2,y1],[x2,y2],[x1,y2]]


class Session(SessionStub):
    def __init__(self) -> None: self.files={}
    async def write_file(self, path: str, data: bytes | str, /) -> int: self.files[path]=data.encode() if isinstance(data, str) else data;return len(self.files[path])
    async def log(self, message: str, /) -> None: pass


class SiteTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self) -> None:
        self.session=Session();r=ToolRegistry();load_python_tools(r,TOOL_MODULES)
        self.executor=ToolExecutor(r,ToolContext(self.session))
    async def call(self,tool_name,**kw):
        result=await self.executor.execute(tool_name,kw)
        self.assertTrue(result.ok,result.content)
        return json.loads(result.content)

    async def test_layout_geometry_and_explicit_constraints(self) -> None:
        a={'id':'A','polygon':rectangle(2,2,6,6),'setback_m':3,'min_area_m2':20,'max_aspect':1.5}
        b={'id':'B','polygon':rectangle(5,5,15,7),'max_aspect':2}
        ret={'id':'R','polygon':rectangle(16,16,18,18),'count_coverage':False}
        result=await self.call('check_site_layout',parcel=rectangle(0,0,20,20),footprints=[a,b,ret],
                               obstacles=[{'id':'wet','polygon':rectangle(14,5,16,8),'buffer_m':1}],
                               separations=[{'a':'A','b':'B','min_distance_m':2}],max_coverage_ratio=.08)
        self.assertFalse(result['ok'])
        self.assertAlmostEqual(result['counted_area_m2'],36)
        self.assertAlmostEqual(result['union_area_m2'],35)
        self.assertAlmostEqual(result['coverage_ratio'],.09)
        self.assertEqual({v['rule'] for v in result['violations']},{'setback','min_area','aspect','exclusion','overlap','separation','coverage'})
        invalid=await self.executor.execute('check_site_layout',{'parcel':[[0,0],[1,1],[0,1],[1,0]],'footprints':[a]})
        self.assertFalse(invalid.ok)

    async def test_route_around_buffer_and_disconnected(self) -> None:
        p=rectangle(0,0,20,20); obs=rectangle(8,5,12,15)
        r=await self.call('route_planar_path',parcel=p,start=[1,10],end=[19,10],obstacles=[{'id':'o','polygon':obs,'buffer_m':1}],clearance_m=1)
        self.assertTrue(r['found']);self.assertGreater(r['length_m'],18)
        path=LineString(r['path']);self.assertGreaterEqual(path.distance(Polygon(obs)),2-1e-7)
        self.assertAlmostEqual(path.length,r['length_m'])
        direct=await self.call('route_planar_path',parcel=p,start=[0,1],end=[20,1]);self.assertEqual(direct['length_m'],20)
        none=await self.call('route_planar_path',parcel=p,start=[1,10],end=[19,10],obstacles=[{'id':'wall','polygon':rectangle(8,-1,12,21)}]);self.assertFalse(none['found'])

    async def test_network_geometry(self) -> None:
        lines=[{'id':'a','type':'road','geom':[[0,5],[10,5]],'width_m':2},
               {'id':'b','type':'road','geom':[[11,5],[19,5]],'width_m':2},
               {'id':'c','type':'mv','geom':[[0,0],[20,20]]}]
        args: RawToolArgs = dict(lines=lines,network_type='road',join_tolerance_m=1,parcel=rectangle(0,0,20,20),points=[{'id':'x','point':[10.5,6],'max_distance_m':1.2}])
        r=await self.call('check_planar_network',**args);self.assertTrue(r['ok']);self.assertEqual(r['length_m'],18);self.assertEqual(r['corridor_union_area_m2'],36);self.assertEqual(len(r['components']),1)
        args.update(join_tolerance_m=.5,min_segment_length_m=9,max_length_m=17,obstacles=[{'id':'o','polygon':rectangle(12,5,14,7)}])
        r=await self.call('check_planar_network',**args)
        self.assertEqual({v['rule'] for v in r['violations']},{'disconnected','segment_length','length_cap','exclusion'})
        mv=await self.call('check_planar_network',lines=lines,network_type='mv',obstacles=[{'id':'o','polygon':rectangle(9,9,12,12)}]);self.assertFalse(mv['ok'])

    async def test_sound_energy_and_three_dimensional_screen(self) -> None:
        sources=[{'id':'s1','point':[0,0,4],'sound_power_db':100},{'id':'s2','point':[0,0,4],'sound_power_db':100}]
        receivers=[{'id':'r','point':[10,0,2]}]
        screen: RawToolArgs = {'id':'barrier','polygon':rectangle(4,-1,6,1),'top_z_m':5}
        r=await self.call('calculate_screened_sound',sources=sources,receivers=receivers,screens=[screen],limit_db=70)
        expected=100-20*math.log10(math.sqrt(104))-11-10+10*math.log10(2)
        self.assertAlmostEqual(r['receivers'][0]['total_db'],expected);self.assertTrue(r['within_limit']);self.assertTrue(all(x['blocked'] for x in r['pairs']))
        screen['top_z_m']=2.5
        r2=await self.call('calculate_screened_sound',sources=sources,receivers=receivers,screens=[screen]);self.assertAlmostEqual(r2['receivers'][0]['total_db']-expected,10);self.assertFalse(r2['pairs'][0]['blocked'])

    async def _model(self):
        buildings=[{'id':"Hall A's",'type':'hall','polygon':rectangle(1,1,11,6),'top_z_m':8,'storeys':2},
                   {'id':'Basin','type':'basin','polygon':rectangle(15,2,18,5),'top_z_m':0,'base_z_m':-.3,'storeys':1,'phase':2}]
        nets=[{'id':'line','type':'mv_power','geom':[[0,0],[1,1]],'phase':1}]
        graph={'nodes':["Hall A's",'Basin','Utility'],'edges':[{'u':'Utility','v':"Hall A's",'type':'utility_feed','via':'line'}]}
        result=await self.call('create_ifc_site_model',path='model.ifc',name='Example 校验',buildings=buildings,networks=nets,graph=graph)
        return result,self.session.files['model.ifc'].decode('ascii')

    async def test_ifc_step_structure_and_payload(self) -> None:
        r,text=await self._model()
        self.assertEqual(r['schema'],'IFC4');self.assertEqual(r['buildings'][0]['gfa_m2'],100);self.assertEqual(r['buildings'][1]['top_z_m'],0)
        self.assertIn("FILE_SCHEMA(('IFC4'));",text);self.assertIn('IFCSIUNIT(*,.LENGTHUNIT.,$,.METRE.);',text)
        self.assertEqual(text.count('=IFCPROJECT('),1);self.assertEqual(text.count('=IFCSITE('),1)
        self.assertEqual(text.count('=IFCBUILDING('),2);self.assertEqual(text.count('=IFCBUILDINGSTOREY('),3);self.assertEqual(text.count('=IFCEXTRUDEDAREASOLID('),2)
        self.assertNotIn('BOUNDINGBOX',text)
        self.assertIn("'Hall A''s'",text);self.assertIn('\\X2\\',text)
        # Check entity identifiers and references outside STEP quoted strings.
        rows=text.split('DATA;\n')[1].split('ENDSEC;')[0].splitlines()
        ids=set();refs=set();guids=[]
        for row in rows:
            if not row: continue
            m=re.fullmatch(r'#(\d+)=([A-Z0-9_]+)\((.*)\);',row);self.assertIsNotNone(m,row)
            assert m is not None
            i,kind,args=m.groups();self.assertNotIn(i,ids);ids.add(i)
            stripped=re.sub(r"'(?:''|[^'])*'",'',args)
            self.assertEqual(stripped.count('('),stripped.count(')'));refs.update(re.findall(r'#(\d+)',stripped))
            if kind in {'IFCPROJECT','IFCSITE','IFCBUILDING','IFCBUILDINGSTOREY','IFCRELAGGREGATES','IFCPROPERTYSET','IFCRELDEFINESBYPROPERTIES'}:
                guid=args.split(',')[0].strip("'");self.assertRegex(guid,r'^[0-3][0-9A-Za-z_$]{21}$');guids.append(guid)
        self.assertTrue(refs<=ids);self.assertEqual(len(guids),len(set(guids)))
        matched=re.search(r"IFCPROPERTYSINGLEVALUE\('json',\$,IFCTEXT\('((?:''|[^'])*)'\),\$\)",text)
        assert matched is not None
        payload=matched.group(1).replace("''", "'")
        data=json.loads(payload);self.assertEqual(data['graph']['edges'][0]['v'],"Hall A's");self.assertEqual(data['networks'][0]['geom'],[[0,0],[1,1]])

    async def test_ifc_reject_invalid_inputs_before_write(self) -> None:
        b={'id':'A','type':'hall','polygon':rectangle(0,0,2,2),'top_z_m':0}
        result=await self.executor.execute('create_ifc_site_model',{'path':'bad.ifc','name':'x','buildings':[b]});self.assertFalse(result.ok);self.assertNotIn('bad.ifc',self.session.files)
        b['top_z_m']=5
        result=await self.executor.execute('create_ifc_site_model',{'path':'bad.ifc','name':'x','buildings':[b],'graph':{'nodes':['A','B'],'edges':[{'u':'A','v':'B','type':'power_feed','via':'missing'}]}});self.assertFalse(result.ok);self.assertNotIn('bad.ifc',self.session.files)

    @unittest.skipUnless(importlib.util.find_spec('ifcopenshell'), 'Optional independent IFC parser not installed')
    async def test_optional_ifc_parser_and_mesh(self) -> None:
        import ifcopenshell
        import ifcopenshell.geom
        _,text=await self._model();model=ifcopenshell.file.from_string(text)
        self.assertEqual(model.schema,'IFC4');self.assertEqual(len(model.by_type('IfcBuilding')),2)
        settings=ifcopenshell.geom.settings();settings.set(settings.USE_WORLD_COORDS,True)
        for b in model.by_type('IfcBuilding'):
            shape=ifcopenshell.geom.create_shape(settings,b)
            verts=shape.geometry.verts;self.assertGreater(len(verts),0)
            self.assertAlmostEqual(max(verts[2::3]),8 if b.Name.startswith('Hall') else 0,places=5)
