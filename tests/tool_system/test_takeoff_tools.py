"""Synthetic regression cases for generic raster, location and BOM utilities."""
import csv
import io
import json
import unittest

from PIL import Image, ImageDraw

from support import RawToolArgs, expect_dict
from test_system import FakeSession
from tool_system.executor import ToolExecutor
from tool_system.loader import load_python_tools
from tool_system.registry import ToolRegistry
from tool_system.types import ToolContext
from tools.bootstrap import TOOL_MODULES


def png(im):
    out=io.BytesIO(); im.save(out,format='PNG'); return out.getvalue()


def draw_symbol(draw,x,y):
    draw.rectangle((x+2,y+2,x+12,y+12),outline='black',width=2)
    draw.line((x+2,y+2,x+12,y+12),fill='black',width=2)


class TakeoffTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self) -> None:
        self.session=FakeSession()
        registry=ToolRegistry(); load_python_tools(registry,TOOL_MODULES)
        self.executor=ToolExecutor(registry,ToolContext(self.session))
        ref=Image.new('RGB',(30,30),'white'); draw_symbol(ImageDraw.Draw(ref),4,5)
        plan=Image.new('RGB',(160,100),'white'); d=ImageDraw.Draw(plan)
        for x,y in [(10,20),(60,40),(110,65)]: draw_symbol(d,x,y)
        self.session.files.update({'legend.png':png(ref),'plan.png':png(plan)})

    async def call(self, name: str, args: RawToolArgs) -> RawToolArgs:
        result = await self.executor.execute(name, args)
        self.assertTrue(result.ok, result.content)
        return expect_dict(json.loads(result.content))

    async def reject(self, name: str, args: RawToolArgs) -> None:
        result = await self.executor.execute(name, args)
        self.assertFalse(result.ok, result.content)


    async def test_image_region_and_components(self) -> None:
        r=await self.call('inspect_image_region',{'path':'plan.png','region':[8,18,25,35]})
        self.assertEqual((r['width'],r['height']),(160,100))
        self.assertGreater(r['dark_fraction'],0)
        self.assertIn('@',r['text_preview'])
        r=await self.call('find_image_components',{'path':'plan.png','region':[0,0,100,100],'limit':1})
        self.assertEqual(r['count'],2); self.assertEqual(r['components'][0]['x'],12)
        self.assertEqual(r['next_offset'],1)
        await self.reject('inspect_image_region',{'path':'plan.png','region':[0,0,161,100]})
        transparent=Image.new('RGBA',(12,12),(0,0,0,0))
        self.session.files['alpha.png']=png(transparent)
        r=await self.call('inspect_image_region',{'path':'alpha.png'})
        self.assertEqual(r['dark_fraction'],0)

    async def test_symbol_matching_and_ambiguity(self) -> None:
        args: RawToolArgs = {'path':'plan.png','template_path':'legend.png','templates':[{'label':'A','region':[4,5,19,20]}],
              'region':[0,0,100,100],'min_score':0.99,'output_csv':'hits.csv'}
        r=await self.call('match_image_symbols',args)
        self.assertEqual(r['candidate_counts'],{'A':2})
        self.assertEqual([v['x'] for v in r['matches']],[10,60])
        rows=list(csv.DictReader(io.StringIO(self.session.files['hits.csv'].decode())))
        self.assertEqual(len(rows),2)
        args['templates'].append({'label':'B','region':[4,5,19,20]})
        r=await self.call('match_image_symbols',args)
        self.assertEqual(r['ambiguous_count'],4)
        args['max_candidates']=1
        r=await self.call('match_image_symbols',args)
        self.assertFalse(r['complete_within_search_settings'])
        args['templates'][0]['region']=[0,0,3,3]
        await self.reject('match_image_symbols',args)

    async def test_symbol_rotation_scale(self) -> None:
        ref=Image.open(io.BytesIO(self.session.files['legend.png'])).crop((4,5,19,20))
        plan=Image.new('RGB',(80,80),'white')
        plan.paste(ref.transpose(Image.Transpose.ROTATE_90).resize((30,30),Image.Resampling.NEAREST),(20,30))
        self.session.files['rotated.png']=png(plan)
        r=await self.call('match_image_symbols',{'path':'rotated.png','template_path':'legend.png',
                          'templates':[{'label':'X','region':[4,5,19,20]}],
                          'scales':[2.0],'rotations':[90],'min_score':0.99})
        self.assertEqual(r['candidate_counts'],{'X':1})
        self.assertEqual((r['matches'][0]['x'],r['matches'][0]['y']),(20,30))

    async def test_point_locations(self) -> None:
        self.session.files['pts.csv']=b'id,cx,cy\na,1,2\nb,3,2\n'
        args={'point_csv':{'path':'pts.csv','id_column':'id'},'transform':{'x':[2,0,0],'y':[0,-1,4]},
              'x_grid':{'boundaries':[0,2,8],'labels':['west','east']},
              'regions':[{'id':'room','vertices':[[0,0],[4,0],[4,4],[0,4]]}],
              'lines':[{'id':'left','vertices':[[0,0],[0,5]]},{'id':'right','vertices':[[4,0],[4,5]]}],
              'output_csv':'located.csv'}
        r=await self.call('locate_plan_points',args)
        a,b=r['locations']; self.assertEqual(a['grid_x'],'east')
        self.assertEqual(a['nearest_lines'],['left','right']); self.assertEqual(a['regions'],['room'])
        self.assertEqual(b['regions'],[]); self.assertEqual(b['nearest_lines'],['right'])
        self.assertEqual(len(list(csv.DictReader(io.StringIO(self.session.files['located.csv'].decode())))),2)
        args['transform']={'x':[0,0,0],'y':[0,1,0]}
        await self.reject('locate_plan_points',args)

    async def test_csv_write_and_aggregate(self) -> None:
        args={'path':'counts.csv','columns':['kind','condition','qty','cost'],
              'rows':[['a','dry',2,'0.1'],['a','dry',3,'0.2'],['b','wet',4,'1.25']]}
        await self.call('write_csv_rows',args)
        r=await self.call('aggregate_csv',{'path':'counts.csv','group_by':['kind','condition'],'sum_columns':['qty','cost'],'output_csv':'totals.csv','limit':1})
        self.assertEqual(r['rows'],[['a','dry','5','0.3',2]])
        self.assertEqual(r['next_offset'],1)
        self.assertIn('b,wet,4,1.25,1',self.session.files['totals.csv'].decode())
        await self.reject('write_csv_rows',{'path':'counts.csv','columns':['a','b'],'rows':[[1]]})
        self.assertIn('kind,condition',self.session.files['counts.csv'].decode())
        self.session.files['bad.csv']=b'a,b\nx,NaN\n'
        await self.reject('aggregate_csv',{'path':'bad.csv','group_by':['a'],'sum_columns':['b']})

    async def test_bom_price_band_and_carton(self) -> None:
        args: RawToolArgs = {'groups':[{'type_mark':'A','condition':'dry','count':3,'parts':[{'item':'box','multiplicity':2}]},
                        {'type_mark':'B','condition':'wet','count':4,'parts':[{'item':'box','multiplicity':1}]}],
              'catalog':[{'item':'box','description':'test box','unit':'EA','carton':6,
                          'bands':[{'minimum':1,'unit_price':'2.00'},{'minimum':10,'unit_price':'1.25'},
                                   {'minimum':12,'unit_price':'1.00'}]}],
              'spare_percent':'5','output_csv':'bom.csv'}
        r=await self.call('calculate_assembly_bom',args)
        self.assertEqual(r['basket_total'],'12.50')
        self.assertEqual(r['procurement_value_at_required_rates'],'15.00')
        self.assertEqual(r['items'],[{'item':'box','required':10,'purchased':12,'unit_price':'1.25'}])
        rows=list(csv.DictReader(io.StringIO(self.session.files['bom.csv'].decode())))
        self.assertEqual([int(x['quantity']) for x in rows],[6,4,12])
        self.assertEqual(rows[-1]['for_type_mark'],'(PURCHASE)')
        args['groups'][0]['parts'][0]['item']='missing'
        await self.reject('calculate_assembly_bom',args)
        args['groups'][0]['parts'][0]['item']='box'; args['catalog'][0]['bands'][0]['minimum']=2
        await self.reject('calculate_assembly_bom',args)
