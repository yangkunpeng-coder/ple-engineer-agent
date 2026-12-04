"""Independent synthetic tests of CFD review utilities; no task answer data."""
from support import SessionStub
from support import RawToolArgs
import json
import unittest

from tool_system.executor import ToolExecutor
from tool_system.loader import load_python_tools
from tool_system.registry import ToolRegistry
from tool_system.types import ToolContext


class Session(SessionStub):
    def __init__(self) -> None:
        self.files = {}
    async def read_file(self, path: str, /) -> bytes:
        return self.files[path]
    async def log(self, message: str, /) -> None:
        pass


class CFDReviewTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self) -> None:
        self.session = Session()
        registry = ToolRegistry()
        load_python_tools(registry, ['tools.engineering.cfd_review','tools.engineering.foam_dictionary'])
        self.executor = ToolExecutor(registry, ToolContext(self.session))

    async def call(self, name, **kwargs):
        result = await self.executor.execute(name, kwargs)
        self.assertTrue(result.ok, result.content)
        return json.loads(result.content)

    async def reject(self, name, **kwargs):
        self.assertFalse((await self.executor.execute(name, kwargs)).ok)

    async def test_period_comparison_and_rounding(self) -> None:
        out = await self.call('derive_plume_time_controls', diameter_m=4, frequency_coefficient=3,
                              samples_per_period=9, minimum_periods=11, startup_seconds=2,
                              observed_period_s=0.7)
        self.assertAlmostEqual(out['expected_frequency_hz'], 1.5)
        self.assertAlmostEqual(out['expected_period_s'], 2/3)
        self.assertEqual(out['write_interval_s'], .0740)
        self.assertGreaterEqual(out['samples_per_period_at_interval'], 9)
        self.assertEqual(out['minimum_end_time_s'], 9.34)
        self.assertAlmostEqual(out['period_signed_difference_percent'], 5)
        self.assertAlmostEqual(out['frequency_signed_difference_percent'], (1/.7-1.5)/1.5*100)

    async def test_startup_unknown_and_invalid_frequency_input(self) -> None:
        base=dict(diameter_m=2,frequency_coefficient=1,samples_per_period=20,minimum_periods=10)
        out=await self.call('derive_plume_time_controls',**base,observed_frequency_hz=.7)
        self.assertIsNone(out['minimum_end_time_s']);self.assertEqual(out['status'],'startup_unconfirmed')
        await self.reject('derive_plume_time_controls',**base,observed_period_s=1,observed_frequency_hz=1)
        await self.reject('derive_plume_time_controls',**base,write_decimal_places=0)

    async def test_les_resolution_and_evidence(self) -> None:
        # Q/(rho cp T sqrt(g)) = 32 -> D*=4 m exactly.
        base=dict(heat_release_w=32*2*1000*300*3,ambient_density_kg_m3=2,specific_heat_j_kg_k=1000,
                  ambient_temperature_k=300,gravity_m_s2=9,resolution_min=4,resolution_max=8,
                  minimum_resolved_tke_fraction=.8,minimum_tke_window_periods=10)
        grids=[dict(grid_id='A',cell_size_m=.8,resolved_tke_fraction=.85,probe_in_region=True),
               dict(grid_id='B',cell_size_m=2,resolved_tke_fraction=.9,tke_window_periods=11,probe_in_region=True,tke_stationarity_confirmed=True),
               dict(grid_id='C',cell_size_m=.8,resolved_tke_fraction=.85,tke_window_periods=3),
               dict(grid_id='D',cell_size_m=.8,resolved_tke_fraction=.7,tke_window_periods=12,probe_in_region=True)]
        out=await self.call('assess_les_resolution',**base,grids=grids)
        self.assertAlmostEqual(out['characteristic_plume_diameter_m'],4)
        a,b,c,d=out['grids'];self.assertTrue(a['resolution_numeric_pass']);self.assertIsNone(a['tke_evidence_pass'])
        self.assertFalse(b['resolution_numeric_pass']);self.assertTrue(b['tke_evidence_pass']);self.assertTrue(b['either_criterion_supported'])
        self.assertFalse(c['tke_evidence_pass']);self.assertFalse(d['tke_evidence_pass'])
        await self.reject('assess_les_resolution',**base,grids=[grids[0],grids[0]])

    async def test_projection_conditions_and_courant(self) -> None:
        base: RawToolArgs = dict(simulated_duration_s=12,case_count=3,basis_simulated_duration_s=10,basis_wall_seconds=1800,
                  conditions=[dict(condition='mesh identity',status='met')],basis_step_count=1000,
                  max_delta_t_s=.02,velocity_m_s=20,local_cell_size_m=.2,max_courant=.9,previous_wall_seconds=3600)
        out=await self.call('project_solver_wallclock',**base)
        self.assertEqual(out['one_case'],dict(seconds=2160,hours=0,minutes=36));self.assertEqual(out['all_cases']['seconds'],6480)
        self.assertAlmostEqual(out['implied_average_step_s'],.01);self.assertAlmostEqual(out['scalar_courant_margin'],-.1)
        self.assertEqual(out['status'],'basis_not_met');self.assertAlmostEqual(out['previous_to_projected_case_ratio'],5/3)
        base['velocity_m_s']=10;base['conditions'][0]['status']='unknown'
        out=await self.call('project_solver_wallclock',**base);self.assertEqual(out['status'],'basis_unconfirmed')
        base['conditions'][0]['status']='met';out=await self.call('project_solver_wallclock',**base)
        self.assertEqual(out['status'],'conditional_projection_only')
        base['max_delta_t_s']=.005;out=await self.call('project_solver_wallclock',**base)
        self.assertEqual(out['status'],'basis_not_met')

    async def test_dictionary_diff_numeric_equivalence_and_paging(self) -> None:
        self.session.files=dict(a=b'// comment\nFoamFile { version 2; } deltaT 1e-3; endTime 30; writeControl timeStep; extra yes;',
                                b=b'/* comment */ FoamFile { version 2.0; } deltaT .001; endTime 20; writeControl adjustableRunTime; maxCo .9;')
        base=dict(delivered_path='a',reference_path='b',overrides={'endTime':'30.0'},limit=2)
        out=await self.call('compare_foam_dictionaries',**base)
        self.assertEqual(out['difference_count'],3);self.assertEqual(out['skipped_nested_blocks'],['FoamFile']);self.assertEqual(out['next_offset'],2)
        self.assertEqual([r['status'] for r in out['differences']],['extra','missing'])
        out=await self.call('compare_foam_dictionaries',**base,offset=2)
        self.assertEqual(out['differences'][0]['key'],'writeControl');self.assertIsNone(out['next_offset'])

    async def test_dictionary_reject_directives_duplicates_and_bad_override(self) -> None:
        self.session.files={'b':b'endTime 10;'}
        for text in (b'#include "bad"',b'endTime 1; endTime 2;',b'FoamFile { version 2;',b'endTime 5',b'endTime "bad;'):
            self.session.files['a']=text
            await self.reject('compare_foam_dictionaries',delivered_path='a',reference_path='b')
        self.session.files['a']=b'endTime 5;'
        await self.reject('compare_foam_dictionaries',delivered_path='a',reference_path='b',overrides={'endTime':'10; x 3'})
