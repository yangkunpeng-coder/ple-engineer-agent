"""Synthetic checks for ambient sensitivity and evidence qualification."""
from support import SessionStub
import json
import unittest
from tool_system.executor import ToolExecutor
from tool_system.loader import load_python_tools
from tool_system.registry import ToolRegistry
from tool_system.types import ToolContext


class Session(SessionStub):
    async def log(self, message: str, /) -> None:
        pass


class LESAmbientTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self) -> None:
        registry = ToolRegistry()
        load_python_tools(registry, ['tools.engineering.les_ambient', 'tools.engineering.cfd_review'])
        self.executor = ToolExecutor(registry, ToolContext(Session()))

    async def call(self, name, **kwargs):
        result = await self.executor.execute(name, kwargs)
        self.assertTrue(result.ok, result.content)
        return json.loads(result.content)

    def state(self, name, temperature=300, **kwargs):
        return dict(state_id=name, temperature_k=temperature, specific_heat_j_kg_k=1000, **kwargs)

    def ambient_inputs(self):
        return dict(heat_release_w=1e7, gravity_m_s2=9.81, cell_size_m=.4,
                    reference=self.state('ref', pressure_pa=100000), resolution_min=5, resolution_max=10)

    async def test_constant_pressure_and_lower_pressure(self) -> None:
        out = await self.call('compare_les_ambient_basis', **self.ambient_inputs(), scenarios=[
            self.state('hot', 320, pressure_pa=100000), self.state('lower_p', 320, pressure_pa=80000),
            self.state('humid', 320, pressure_pa=100000, vapor_partial_pressure_pa=2000)])
        hot, lower, humid = out['scenarios']
        ref = out['reference']
        self.assertAlmostEqual(ref['density_kg_m3'],100000/(287.05*300))
        self.assertAlmostEqual(hot['diameter_change_percent'],0)
        self.assertLess(hot['density_kg_m3'],ref['density_kg_m3'])
        self.assertAlmostEqual(lower['characteristic_plume_diameter_m']/ref['characteristic_plume_diameter_m'],(1/.8)**.4)
        self.assertGreater(humid['diameter_change_percent'],0)

    async def test_fixed_density_and_archived_comparison(self) -> None:
        base=self.ambient_inputs();base['reference']=self.state('ref', density_kg_m3=1.2)
        out=await self.call('compare_les_ambient_basis', **base, scenarios=[self.state('hot', 330,density_kg_m3=1.2)],reported_reference_diameter_m=3)
        self.assertAlmostEqual(out['scenarios'][0]['diameter_change_percent'],100*((300/330)**.4-1))
        self.assertAlmostEqual(out['archived_comparison']['recomputed_minus_reported_m'],out['reference']['characteristic_plume_diameter_m']-3)

    async def test_invalid_ambient_input(self) -> None:
        for bad in [self.state('a'),self.state('a',density_kg_m3=1,pressure_pa=100000),
                    self.state('a',pressure_pa=1000,vapor_partial_pressure_pa=1000),self.state('a',density_kg_m3=1,vapor_partial_pressure_pa=0),self.state('ref',pressure_pa=100000)]:
            result=await self.executor.execute('compare_les_ambient_basis',dict(**self.ambient_inputs(),scenarios=[bad]))
            self.assertFalse(result.ok)

    async def test_roi_and_stationarity_evidence(self) -> None:
        grid=dict(cell_size_m=.8,resolved_tke_fraction=.85,tke_window_periods=12,probe_in_region=True)
        out=await self.call('assess_les_resolution',heat_release_w=32*2*1000*300*3,ambient_density_kg_m3=2,
                            specific_heat_j_kg_k=1000,ambient_temperature_k=300,gravity_m_s2=9,
                            resolution_min=4,resolution_max=8,minimum_resolved_tke_fraction=.8,minimum_tke_window_periods=10,
                            grids=[dict(grid_id='unknown',**grid),dict(grid_id='yes',**grid,cell_size_representative=True,tke_stationarity_confirmed=True),
                                   dict(grid_id='no',**grid,cell_size_representative=False,tke_stationarity_confirmed=False)])
        unknown, yes, no=out['grids']
        self.assertTrue(unknown['resolution_numeric_pass']);self.assertTrue(unknown['tke_numeric_pass'])
        self.assertIsNone(unknown['resolution_evidence_pass']);self.assertIsNone(unknown['tke_evidence_pass']);self.assertFalse(unknown['either_criterion_supported'])
        self.assertTrue(yes['both_criteria_supported'])
        self.assertFalse(no['resolution_evidence_pass']);self.assertFalse(no['tke_evidence_pass']);self.assertFalse(no['either_criterion_supported'])
