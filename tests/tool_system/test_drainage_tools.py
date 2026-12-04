"""Independent analytic examples; no task-specific data or grader dependencies."""
from support import SessionStub
import json
import math
import unittest

from tool_system.executor import ToolExecutor
from tool_system.loader import load_python_tools
from tool_system.registry import ToolRegistry
from tool_system.types import ToolContext


class Session(SessionStub):
    async def log(self, text: str, /) -> None:
        pass


class DrainageTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self) -> None:
        registry = ToolRegistry()
        load_python_tools(registry, ('tools.engineering.drainage',))
        self.executor = ToolExecutor(registry, ToolContext(Session()))

    async def call(self, name, **kwargs):
        result = await self.executor.execute(name, kwargs)
        self.assertTrue(result.ok, result.content)
        return json.loads(result.content)

    async def reject(self, name, **kwargs):
        self.assertFalse((await self.executor.execute(name, kwargs)).ok)

    async def test_weir_geometry_and_target(self) -> None:
        args = dict(crest_elevation_ft=100, berm_elevation_ft=102,
                    design_water_elevation_ft=99, effective_length_ft=10,
                    coefficient_us=3, required_design_freeboard_ft=2)
        out = await self.call('check_weir_capacity', **args)
        self.assertEqual(out['design_freeboard_ft'], 3)
        self.assertEqual(out['crest_above_design_water_ft'], 1)
        self.assertAlmostEqual(out['conditional_free_flow_capacity_cfs'], 30*2**1.5)
        self.assertIsNone(out['target_within_screened_capacity'])
        self.assertEqual(out['tailwater_screen'],'unknown_assume_free')
        out = await self.call('check_weir_capacity', **args, overflow_target_cfs=60,
                              overflow_residual_freeboard_ft=1, tailwater_elevation_ft=98)
        self.assertAlmostEqual(out['conditional_free_flow_capacity_cfs'], 30)
        self.assertAlmostEqual(out['conditional_required_effective_length_ft'],20)
        self.assertAlmostEqual(out['conditional_required_head_ft'],2**(2/3))
        self.assertFalse(out['target_within_screened_capacity'])
        self.assertTrue(out['design_freeboard_meets_input'])

    async def test_weir_submergence_and_impossible_reserve(self) -> None:
        args = dict(crest_elevation_ft=100, berm_elevation_ft=102,
                    design_water_elevation_ft=101, effective_length_ft=10,
                    coefficient_us=3, required_design_freeboard_ft=2, overflow_target_cfs=10)
        out=await self.call('check_weir_capacity', **args, tailwater_elevation_ft=100)
        self.assertIsNone(out['conditional_free_flow_capacity_cfs'])
        self.assertIsNone(out['target_within_screened_capacity'])
        self.assertTrue(out['design_water_at_or_above_crest'])
        self.assertFalse(out['design_freeboard_meets_input'])
        out=await self.call('check_weir_capacity', **args, overflow_residual_freeboard_ft=3)
        self.assertEqual(out['available_overflow_head_ft'],0)
        self.assertFalse(out['overflow_residual_freeboard_possible'])
        self.assertIsNone(out['conditional_required_effective_length_ft'])
        await self.reject('check_weir_capacity', **(args | {'coefficient_us':0}))
        await self.reject('check_weir_capacity', **(args | {'berm_elevation_ft':99}))

    async def test_stage_storage_exact_and_discrepancy(self) -> None:
        contours=[dict(elevation_ft=0,area_sqft=43560,reported_storage_acft=0),
                  dict(elevation_ft=2,area_sqft=87120,reported_storage_acft=2.9),
                  dict(elevation_ft=3,area_sqft=87120,reported_storage_acft=5)]
        out=await self.call('calculate_stage_storage',contours=contours[::-1],query_elevations_ft=[0,1,2,2.5,3])
        self.assertEqual([r['cumulative_storage_acft'] for r in out['stages']],[0,3,5])
        self.assertEqual([r['storage_acft'] for r in out['queries']],[0,1.25,3,4,5])
        self.assertAlmostEqual(out['stages'][1]['reported_minus_computed_acft'],-0.1)
        self.assertEqual(out['discrepancy_count'],1)
        await self.reject('calculate_stage_storage',contours=contours,query_elevations_ft=[4])
        await self.reject('calculate_stage_storage',contours=[*contours, contours[0]])
        await self.reject('calculate_stage_storage',contours=[*contours, dict(elevation_ft=4, area_sqft=1)])
        await self.reject('calculate_stage_storage',contours=[dict(elevation_ft=0,area_sqft=2,typo=1),contours[1]])

    async def test_hydrograph_interior_peak_and_sample_semantics(self) -> None:
        samples=[dict(time_h=0,inflow_cfs=10,outflow_cfs=0),dict(time_h=2,inflow_cfs=0,outflow_cfs=10)]
        out=await self.call('check_hydrograph_storage',samples=samples,available_storage_acft=0.3,detail_limit=0)
        self.assertAlmostEqual(out['total_inflow_acft'],36000/43560)
        self.assertAlmostEqual(out['total_outflow_acft'],36000/43560)
        self.assertAlmostEqual(out['peak_storage_acft'],18000/43560)
        self.assertEqual(out['peak_time_h'],1)
        self.assertEqual(out['final_storage_acft'],0)
        self.assertFalse(out['within_supplied_capacity'])
        self.assertTrue(out['details_truncated'])
        other=await self.call('check_hydrograph_storage',samples=samples,sample_method='interval_end_mean')
        self.assertAlmostEqual(other['final_storage_acft'],-72000/43560)
        self.assertTrue(other['negative_storage_detected'])
        self.assertEqual(other['peak_storage_acft'],0)
        await self.reject('check_hydrograph_storage',samples=samples[::-1])

    async def test_manning_rectangular_known_depth(self) -> None:
        # Rectangular section b=4, y=1: A=4, P=6, R=2/3.
        q=1.486/0.02*4*(2/3)**(2/3)*math.sqrt(0.01)
        args=dict(flow_cfs=q,bottom_width_ft=4,side_slope_h_to_v=0,
                  bed_slope_ft_per_ft=0.01,manning_n=0.02,maximum_depth_ft=2,
                  required_freeboard_ft=0.5,allowable_velocity_fps=1,allowable_shear_psf=1)
        out=await self.call('calculate_open_channel',**args)
        self.assertAlmostEqual(out['normal_depth_ft'],1)
        self.assertAlmostEqual(out['velocity_fps'],q/4)
        self.assertAlmostEqual(out['hydraulic_radius_ft'],2/3)
        self.assertAlmostEqual(out['mean_boundary_shear_psf'],62.4*(2/3)*0.01)
        self.assertAlmostEqual(out['froude_number'],q/4/math.sqrt(9.80665/0.3048))
        self.assertTrue(out['within_required_freeboard_capacity'])
        self.assertFalse(out['velocity_meets_input'])
        self.assertTrue(out['shear_meets_input'])
        out=await self.call('calculate_open_channel',**(args | {'required_freeboard_ft':1.5}))
        self.assertTrue(out['within_bank_capacity'])
        self.assertFalse(out['within_required_freeboard_capacity'])

    async def test_manning_triangular_dry_and_overflow(self) -> None:
        args=dict(flow_cfs=0,bottom_width_ft=0,side_slope_h_to_v=2,
                  bed_slope_ft_per_ft=0.01,manning_n=0.03,maximum_depth_ft=1)
        out=await self.call('calculate_open_channel',**args)
        self.assertEqual(out['normal_depth_ft'],0)
        self.assertIsNone(out['froude_number'])
        out=await self.call('calculate_open_channel',**(args | {'flow_cfs':10000}))
        self.assertFalse(out['within_bank_capacity'])
        self.assertIsNone(out['normal_depth_ft'])
        await self.reject('calculate_open_channel',**(args | {'side_slope_h_to_v':0}))
        await self.reject('calculate_open_channel',**(args | {'required_freeboard_ft':2}))
