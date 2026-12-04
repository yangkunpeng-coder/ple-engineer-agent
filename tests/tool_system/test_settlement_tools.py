"""Synthetic independent settlement and monitoring tests via public tool interface."""
from support import RawToolArgs, SessionStub
import json
import math
import unittest
from tool_system.executor import ToolExecutor
from tool_system.loader import load_python_tools
from tool_system.registry import ToolRegistry
from tool_system.types import ToolContext


class Session(SessionStub):
    async def log(self, message: str, /) -> None:
        pass


class SettlementTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self) -> None:
        r=ToolRegistry()
        load_python_tools(r,['tools.engineering.settlement'])
        self.executor=ToolExecutor(r,ToolContext(Session()))

    async def call(self,name,**args):
        result=await self.executor.execute(name,args)
        self.assertTrue(result.ok,result.content)
        return json.loads(result.content)

    async def primary(self, **overrides):
        args=dict(layers=[dict(layer_id='a',thickness=10,initial_effective_stress=100,
                               stress_increase=100,compression_index=.3,initial_void_ratio=.5,
                               preconsolidation_stress=150,recompression_index=.06)],
                  length_unit='ft',stress_unit='kPa',method='normally_consolidated')
        args.update(overrides)
        return await self.call('calculate_primary_settlement',**args)

    async def test_primary_nc_and_unknown_immediate(self) -> None:
        a=await self.primary(total_settlement_limit=1)
        self.assertAlmostEqual(a['primary_settlement'],24*math.log10(2))
        self.assertIsNone(a['total_settlement']);self.assertIsNone(a['total_within_limit'])
        self.assertTrue(a['primary_alone_exceeds_limit'])
        a=await self.primary(immediate_settlement=.5,total_settlement_limit=1)
        self.assertAlmostEqual(a['total_settlement'],24*math.log10(2)+.5)
        self.assertFalse(a['total_within_limit'])

    async def test_split_stress_history_and_recompression_only(self) -> None:
        a=await self.primary(method='stress_history')
        self.assertAlmostEqual(a['primary_settlement'],4.8*math.log10(1.5)+24*math.log10(2/1.5))
        self.assertAlmostEqual(a['layers'][0]['OCR'],1.5)
        layers=[dict(layer_id='a',thickness=1,initial_effective_stress=100,stress_increase=20,
                     compression_index=.3,initial_void_ratio=.5,preconsolidation_stress=150,recompression_index=.06)]
        a=await self.primary(layers=layers,length_unit='m',method='stress_history')
        self.assertEqual(a['settlement_unit'],'mm');self.assertEqual(a['layers'][0]['virgin'],0)
        self.assertAlmostEqual(a['primary_settlement'],40*math.log10(1.2))
        layers[0]['preconsolidation_stress']=90
        bad=await self.executor.execute('calculate_primary_settlement',dict(layers=layers,length_unit='m',stress_unit='kPa',method='stress_history'))
        self.assertFalse(bad.ok)

    async def test_multilayer_and_zero_increment(self) -> None:
        layer=dict(thickness=1,initial_effective_stress=100,stress_increase=0,compression_index=.3,initial_void_ratio=.5)
        a=await self.primary(layers=[dict(layer_id='a',**layer),dict(layer_id='b',**(layer|{'stress_increase':100}))],length_unit='m')
        self.assertEqual(a['layers'][0]['primary'],0)
        self.assertAlmostEqual(a['primary_settlement'],200*math.log10(2))

    async def test_consolidation_time_units_and_drainage(self) -> None:
        args=dict(thickness=2,length_unit='m',cv=1e-4,cv_unit='cm2/s',target_percent=[50,90],elapsed_days=0)
        a=await self.call('estimate_consolidation_time',**args,drainage='double')
        b=await self.call('estimate_consolidation_time',**args,drainage='single')
        self.assertAlmostEqual(a['cv_m2_day'],.000864)
        self.assertAlmostEqual(a['targets'][0]['days'],math.pi/16/.000864)
        self.assertAlmostEqual(a['targets'][1]['days'],.848/.000864)
        self.assertAlmostEqual(b['targets'][1]['days'],4*a['targets'][1]['days'])
        self.assertEqual(a['model_degree_percent'],0)
        a=await self.call('estimate_consolidation_time',**(args|{'elapsed_days':.848/.000864}),drainage='double')
        self.assertAlmostEqual(a['model_degree_percent'],90,delta=.1)

    async def test_strain_integration(self) -> None:
        a=await self.call('calculate_strain_settlement',layers=[dict(thickness=2,influence_factor=.5,modulus=100),dict(thickness=3,influence_factor=.2,modulus=200)],net_pressure=2,stress_unit='kPa',length_unit='ft',correction_c1=.8,correction_c2=1)
        self.assertAlmostEqual(a['influence_integral'],.013)
        self.assertAlmostEqual(a['settlement'],.013*2*.8*12)
        self.assertEqual(a['total_depth'],5)

    async def test_monitoring_actual_dates_and_sign(self) -> None:
        rounds: list[RawToolArgs] = [dict(reading_date=d,readings={'A':a,'B':b}) for d,a,b in [('2026-01-01',0,0),('2026-01-03',-.1,-.05),('2026-01-08',-.2,-.1),('2026-01-10',-.4,-.2),('2026-01-12',-.6,-.3)]]
        a=await self.call('summarize_settlement_monitoring',rounds=rounds,unit='in',downward_sign='negative',window_intervals=2)
        self.assertEqual(a['worst_downward_points'],['A']);self.assertEqual(a['worst_downward_value'],.6)
        self.assertAlmostEqual(a['initial_rate_per_day'],.2/7)
        self.assertAlmostEqual(a['recent_rate_per_day'],.4/4)
        self.assertEqual(a['rate_comparison'],'increasing');self.assertAlmostEqual(a['all_point_spread'],.3)
        a=await self.call('summarize_settlement_monitoring',rounds=rounds,unit='in',downward_sign='negative',window_intervals=2,rate_tolerance=.1)
        self.assertEqual(a['rate_comparison'],'unchanged_within_tolerance')
        rounds[2]['readings'].pop('B')
        bad=await self.executor.execute('summarize_settlement_monitoring',dict(rounds=rounds,unit='in',downward_sign='negative',window_intervals=2))
        self.assertFalse(bad.ok)
