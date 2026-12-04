"""Synthetic regression cases; no task-specific solution or grader data."""
import json
import unittest

from support import RawToolArgs, expect_dict
from test_system import FakeSession
from tool_system.executor import ToolExecutor
from tool_system.loader import load_python_tools
from tool_system.registry import ToolRegistry
from tool_system.types import ToolContext
from tools.bootstrap import TOOL_MODULES


def box(name: str, lo: list[int], hi: list[int]) -> RawToolArgs:
    return dict(id=name, low=lo, high=hi)


def segment(name: str, service: str, start: list[int], end: list[int], section: tuple[int, int]=(2,2)) -> RawToolArgs:
    return dict(id=name,service=service,start=start,end=end,section_mm=list(section))


class OffsetMEPTests(unittest.IsolatedAsyncioTestCase):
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


    def offset_args(self) -> RawToolArgs:
        return dict(moving=[box('a',[0,0,0],[6,5,10]),box('b',[10,0,0],[16,5,10])],
                    fixed=[box('column',[1,1,0],[3,4,30])],
                    candidate_offsets_mm=[[0,0],[4,0],[-10,0],[10,0]],
                    grid_origin_mm=[0,0],grid_pitch_mm=[10,10],
                    bounds=box('room',[0,-5,-5],[25,15,30]))

    async def test_offsets_rank_and_keep_group(self) -> None:
        args=self.offset_args()
        r=await self.call('rank_equipment_offsets',**args)
        self.assertEqual(r['status'],'ranked')
        self.assertEqual(r['best_tested']['offset_mm'],[4,0])
        self.assertEqual(r['best_tested']['off_grid_boxes'],2)
        self.assertEqual(r['rejected']['fixed_clash'],1)
        self.assertEqual(r['rejected']['outside_bounds'],2)
        self.assertEqual(r,await self.call('rank_equipment_offsets',**args))
        args['bounds']['high'][0]=30
        r=await self.call('rank_equipment_offsets',**args)
        self.assertEqual(r['best_tested']['offset_mm'],[10,0])
        self.assertEqual(r['best_tested']['off_grid_boxes'],0)

    async def test_offsets_budget_and_internal_clash(self) -> None:
        args=self.offset_args(); r=await self.call('rank_equipment_offsets',**args,max_box_tests=1)
        self.assertEqual(r['status'],'budget_exhausted');self.assertEqual(r['box_tests'],1)
        args['moving'][1]['low'][0]=5
        r=await self.call('rank_equipment_offsets',**args)
        self.assertEqual(r['status'],'no_feasible_offset');self.assertEqual(r['rejected']['internal_clash'],4)
        args['moving'][1]['id']='a'
        await self.reject('rank_equipment_offsets',**args)

    async def test_index_reduces_obstacle_checks(self) -> None:
        # Most obstacles are remote on a fixed coordinate; none may be silently skipped
        # on the actual crossing. Budget too small for an unindexed exhaustive scan.
        obstacles=[box(f'o{i}',[i*3,100,100],[i*3+1,101,101]) for i in range(250)]
        obstacles.append(box('wall',[4,-1,-1],[6,1,1]))
        args: RawToolArgs = dict(start=[0,0,0],end=[10,0,0],x_levels_mm=[0,4,6,10],y_levels_mm=[0,3],z_levels_mm=[0],
                  obstacles=obstacles,half_extent_mm=[.5,.5,.5],max_box_tests=550)
        r=await self.call('route_rectilinear_3d',**args)
        self.assertEqual(r['status'],'found');self.assertEqual(r['length_mm'],16)
        self.assertLessEqual(r['box_tests'],550);self.assertEqual(r['index_tests'],7*251)
        for a,b in zip(r['vertices_mm'],r['vertices_mm'][1:], strict=False):
            self.assertTrue(any(max(a[i],b[i])<obstacles[-1]['low'][i]-.5 or min(a[i],b[i])>obstacles[-1]['high'][i]+.5 for i in range(3)))

    def diagnostics_args(self) -> RawToolArgs:
        return dict(segments=[segment('tray','tray',[0,0,8],[10,0,8]),
                              segment('power','power',[0,5,8],[10,5,8]),
                              segment('pipe','water',[0,0,4],[10,0,4]),
                              segment('riser','water',[20,0,-4],[20,0,12]),
                              segment('under','water',[20,0,-2],[30,0,-2])],
                    finished_floor_mm=0,clear_height_mm=6,
                    sprinklers=[dict(id='head',deflector_mm=[5,0,10],min_vertical_mm=2),
                                dict(id='remote',deflector_mm=[99,99,10],min_vertical_mm=2)],
                    equipment_zones=[dict(box=box('pdu',[4,-1,0],[6,1,3]),service='water',min_vertical_mm=2)],
                    separations=[dict(service_a='tray',service_b='power',min_gap_mm=4)],
                    detail_path='diagnostics.json')

    async def test_clearance_and_elevation_splits(self) -> None:
        args=self.diagnostics_args();r=await self.call('check_mep_clearances',**args)
        self.assertEqual(r['violation_count'],3) # sprinkler tray, PDU pipe, tray-power
        self.assertFalse(r['passed'])
        full=json.loads(self.session.files['diagnostics.json'])
        head={(x['id'],x['service']):x for x in full['sprinkler_clearances']}
        self.assertEqual(head['head','tray']['clearance_mm'],1)
        self.assertIsNone(head['remote','tray']['passed'])
        self.assertEqual(full['equipment_clearances'][0]['clearance_mm'],0)
        self.assertEqual(full['separation_summaries'][0]['minimum_best_axis_gap_mm'],3)
        water=r['services']['water']
        self.assertEqual((water['below_floor_mm'],water['clear_height_band_mm'],water['above_band_mm'],water['total_mm']),(14,16,6,36))
        self.assertEqual(water['entirely_below_floor_segments_mm'],10)

    async def test_clearance_crossing_and_margin(self) -> None:
        args=self.diagnostics_args()
        args['sprinklers']=[dict(id='head',deflector_mm=[5,2,8],min_vertical_mm=0,plan_margin_mm=1)]
        args['equipment_zones']=[];args['separations']=[]
        r=await self.call('check_mep_clearances',**args)
        head=next(x for x in r['sprinkler_clearances'] if x['service']=='tray')
        self.assertEqual(head['clearance_mm'],-1);self.assertFalse(head['passed'])
        args['detail_path']='invalid.txt';await self.reject('check_mep_clearances',**args)
        self.assertNotIn('invalid.txt',self.session.files)
        args['detail_path']=None;args['separations']=[dict(service_a='tray',service_b='missing',min_gap_mm=1)]
        await self.reject('check_mep_clearances',**args)

    async def test_detail_report_limits_context(self) -> None:
        args=self.diagnostics_args();args['sprinklers']=[dict(id=f'h{i}',deflector_mm=[5,0,10],min_vertical_mm=2) for i in range(104)]
        r=await self.call('check_mep_clearances',**args)
        self.assertEqual(r['sprinkler_clearances_count'],312)
        self.assertEqual(len(r['sprinkler_clearances']),8)
        self.assertEqual(len(json.loads(self.session.files['diagnostics.json'])['sprinkler_clearances']),312)
        self.assertLess(len(json.dumps(r)),20000)
