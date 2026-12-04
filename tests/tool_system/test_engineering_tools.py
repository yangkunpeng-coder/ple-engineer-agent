"""Offline tests for reusable CAD, calculations, schedule and deliverables."""
from support import SessionStub
import io
import json
import math
import unittest
import zipfile

from ezdxf.filemanagement import new

from tool_system.executor import ToolExecutor
from tool_system.loader import load_python_tools
from tool_system.registry import ToolRegistry
from tool_system.types import ToolContext
from tools.bootstrap import TOOL_MODULES


class Session(SessionStub):
    def __init__(self) -> None:
        self.files = {}
    async def read_file(self, path: str, /) -> bytes:
        return self.files[path]
    async def write_file(self, path: str, data: bytes | str, /) -> int:
        self.files[path] = data.encode() if isinstance(data, str) else data
        return len(self.files[path])
    async def log(self, message: str, /) -> None:
        pass


class EngineeringToolsTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self) -> None:
        self.session = Session()
        registry = ToolRegistry()
        load_python_tools(registry, TOOL_MODULES)
        self.executor = ToolExecutor(registry, ToolContext(self.session))

    async def call(self, name, **kwargs):
        result = await self.executor.execute(name, kwargs)
        self.assertTrue(result.ok, result.content)
        return json.loads(result.content)

    async def test_dxf_inventory_and_entities(self) -> None:
        doc = new('R2010')
        doc.units = 2
        doc.layers.new('PIPES')
        doc.layers.new('LABELS')
        m = doc.modelspace()
        m.add_text('PIPE A', dxfattribs={'insert':(3,4),'layer':'LABELS'})
        m.add_mtext('PIPE B', dxfattribs={'insert':(5,6),'layer':'LABELS'})
        m.add_line((0,0),(3,4),dxfattribs={'layer':'PIPES'})
        m.add_lwpolyline([(0,0,0),(1,0,0.5),(1,2,0)],format='xyb',dxfattribs={'layer':'PIPES'})
        m.add_circle((1,1),2)
        m.add_arc((2,2),1,0,90)
        m.add_polyline3d([(0,0,0),(1,1,1)])
        block = doc.blocks.new('VALVE')
        block.add_line((0,0),(1,1))
        m.add_blockref('VALVE',(5,5))
        doc.layouts.new('Sheet A').add_text('Sheet note')
        stream = io.StringIO()
        doc.write(stream)
        self.session.files['drawing.dxf'] = stream.getvalue().encode('utf-8')
        info = await self.call('inspect_dxf',path='drawing.dxf')
        self.assertEqual(info['insunits_code'],2)
        self.assertIn('PIPES',info['layers'])
        self.assertEqual(next(x for x in info['layouts'] if x['name']=='Model')['entity_count'],8)
        first = await self.call('query_dxf_entities',path='drawing.dxf',layers=['labels'],text_contains='pipe',limit=1)
        self.assertEqual(first['matched_count'],2)
        self.assertEqual(first['next_offset'],1)
        second = await self.call('query_dxf_entities',path='drawing.dxf',layers=['labels'],text_contains='pipe',offset=1)
        self.assertEqual(second['entities'][0]['text'],'PIPE B')
        geom = await self.call('query_dxf_entities',path='drawing.dxf',max_vertices=2)
        self.assertEqual(len(geom['entities']),8)
        poly = next(x for x in geom['entities'] if x['type']=='LWPOLYLINE')
        self.assertTrue(poly['vertices_truncated'])
        self.assertEqual(poly['vertices'][1][2],0.5)
        self.assertEqual((await self.call('query_dxf_entities',path='drawing.dxf',space='block:VALVE'))['matched_count'],1)
        self.assertEqual((await self.call('query_dxf_entities',path='drawing.dxf',space='Sheet A'))['matched_count'],1)
        self.assertFalse((await self.executor.execute('query_dxf_entities',{'path':'drawing.dxf','space':'absent'})).ok)

    async def test_dxf_formatted_multiline_text_filter(self) -> None:
        doc = new('R2010')
        doc.modelspace().add_mtext(r'\LFeeder\l\PSecond line')
        doc.modelspace().add_text('Other label')
        stream = io.StringIO()
        doc.write(stream)
        self.session.files['formatted.dxf'] = stream.getvalue().encode('utf-8')
        out = await self.call('query_dxf_entities', path='formatted.dxf', text_contains='SECOND LINE')
        self.assertEqual(out['matched_count'], 1)
        self.assertEqual(out['entities'][0]['type'], 'MTEXT')
        out = await self.call('query_dxf_entities', path='formatted.dxf', text_contains='feeder')
        self.assertEqual(out['matched_count'], 1)

    async def test_pipe_calculation(self) -> None:
        args = dict(flow_gpm=100,inside_diameter_in=4,length_ft=100,density_kg_m3=1000,dynamic_viscosity_pa_s=0.001,roughness_ft=0.0001,minor_loss_k=2,darcy_friction_factor=0.02)
        out = await self.call('calculate_pipe_hydraulics',**args)
        # Independent US unit hand calculation: one ft³ = 1728/231 US gal.
        area=math.pi*(4/12)**2/4
        v=100*231/1728/60/area
        self.assertAlmostEqual(out['volume_gal'],area*100*1728/231,places=8)
        self.assertAlmostEqual(out['velocity_fps'],v,places=8)
        self.assertAlmostEqual(out['total_loss_head_ft'],(0.02*100/(4/12)+2)*v*v/(2*9.80665/0.3048),places=8)
        args.pop('darcy_friction_factor')
        self.assertEqual((await self.call('calculate_pipe_hydraulics',**args))['friction_method'],'Haaland approximation')
        args['flow_gpm']=0
        self.assertEqual((await self.call('calculate_pipe_hydraulics',**args))['total_loss_head_ft'],0)
        args['flow_gpm']=0.1
        laminar=await self.call('calculate_pipe_hydraulics',**args)
        self.assertAlmostEqual(laminar['darcy_friction_factor'],64/laminar['reynolds'])
        args['inside_diameter_in']=0
        self.assertFalse((await self.executor.execute('calculate_pipe_hydraulics',args)).ok)

    async def test_curve(self) -> None:
        points=[{'x':10,'y':40},{'x':0,'y':60},{'x':20,'y':10}]
        self.assertEqual((await self.call('interpolate_curve',points=points,x=5))['y'],50)
        self.assertEqual((await self.call('interpolate_curve',points=points,x=20))['y'],10)
        self.assertFalse((await self.executor.execute('interpolate_curve',{'points':points,'x':21})).ok)
        self.assertFalse((await self.executor.execute('interpolate_curve',{'points':[*points, points[0]],'x':5})).ok)

    async def test_schedule_midnight_and_overlap(self) -> None:
        rows=[{'id':'a','start_h':20,'finish_h':28,'quantity':80,'resources':['crew']},
              {'id':'b','start_h':24,'finish_h':26,'quantity':30,'resources':['crew']},
              {'id':'c','start_h':28,'finish_h':30,'resources':['crew']}]
        out=await self.call('check_schedule_resources',activities=rows,daily_quantity_limit=65)
        self.assertEqual(out['daily'],[{'day':0,'quantity':40},{'day':1,'quantity':70}])
        self.assertEqual(out['overlap_count'],1)
        self.assertEqual(out['daily_limit_violation_count'],1)
        self.assertFalse(out['valid_for_checked_constraints'])
        self.assertFalse((await self.executor.execute('check_schedule_resources',{'activities':[{'id':'x','start_h':1,'finish_h':1,'quantity':5}]})).ok)

    async def test_csv_validator(self) -> None:
        self.session.files['x.csv']=b'ID,value,other\na,1,foo\nb,N/A,bar\nb,NaN,baz\nc,TBD,baz\nd,Inf,xx\ne,2\n'
        out=await self.call('validate_csv',path='x.csv',required_columns=['id','value'],numeric_columns=['value'],nullable_numeric_columns=['value'],unique_key_columns=['id'])
        self.assertEqual(out['issue_count'],5)
        self.assertEqual(out['row_count'],6)
        self.assertFalse(out['valid'])
        self.session.files['x.csv']=b'ID,value\na,1\nb,--\n'
        self.assertTrue((await self.call('validate_csv',path='x.csv',required_columns=['id','value'],numeric_columns=['value'],nullable_numeric_columns=['value']))['valid'])
        self.assertFalse((await self.executor.execute('validate_csv',{'path':'x.csv','required_columns':['id'],'null_tokens':['NaN']})).ok)

    async def test_archive_contents_and_paths(self) -> None:
        self.session.files.update({'a.csv':b'x,y\n1,2\n','b.md':b'# Report'})
        members=[{'path':'a.csv','name':'data/a.csv'},{'path':'b.md','name':'b.md'}]
        out=await self.call('create_zip_archive',path='output.zip',files=members)
        with zipfile.ZipFile(io.BytesIO(self.session.files['output.zip'])) as z:
            self.assertEqual(z.namelist(),out['members'])
            self.assertEqual(z.read('data/a.csv'),self.session.files['a.csv'])
            self.assertIsNone(z.testzip())
        old=self.session.files['output.zip']
        for bad in ('../a','/a','x\\a','C:/a'):
            self.assertFalse((await self.executor.execute('create_zip_archive',{'path':'output.zip','files':[{'path':'a.csv','name':bad}]})).ok)
        self.assertEqual(self.session.files['output.zip'],old)
