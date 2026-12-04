"""Independent synthetic tests for threshold and validation arithmetic."""
from support import SessionStub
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


class ValidationTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self) -> None:
        self.session = Session()
        registry = ToolRegistry()
        load_python_tools(registry, ['tools.engineering.validation'])
        self.executor = ToolExecutor(registry, ToolContext(self.session))

    async def call(self, name, **kwargs):
        result = await self.executor.execute(name, kwargs)
        self.assertTrue(result.ok, result.content)
        return json.loads(result.content)

    async def crossings(self, text, criteria, **kwargs):
        self.session.files['series'] = text.encode()
        return await self.call('analyze_threshold_crossings', path='series', time_column='t',
                               time_unit='min', value_unit='degC', criteria=criteria, **kwargs)

    async def test_crossing_interpolation_baseline_gap_and_values(self) -> None:
        out = await self.crossings('# source metadata\n\nt,mean,max\n0,20,20\n10,40,100\n20,90,150\n30,120,180\n', [
            dict(criterion_id='mean',column='mean',threshold=80,baseline=20),
            dict(criterion_id='max',column='max',threshold=70,baseline=20)], report_columns=['mean','max'])
        self.assertEqual(out['governing_criteria'], ['max'])
        self.assertAlmostEqual(out['governing_time'], 8.75)
        self.assertEqual(out['rounded_governing_time'], 9)
        self.assertAlmostEqual(out['criteria'][0]['crossing_time'], 20+10/3)
        self.assertAlmostEqual(out['inter_criterion_gaps'][0]['second_minus_first'],8.75-(20+10/3))
        self.assertAlmostEqual(out['raw_values_at_governance']['mean'],37.5)
        self.assertAlmostEqual(out['second_report_column_minus_first'],52.5)
        self.assertEqual(out['criteria'][1]['bracket'][1]['time'], 10)

    async def test_nonmonotone_first_crossing_exact_ties_and_below(self) -> None:
        out = await self.crossings('t,a,b\n0,0,10\n2,8,2\n4,0,10\n6,10,0\n', [
            dict(criterion_id='rise',column='a',threshold=4),
            dict(criterion_id='fall',column='b',threshold=6,direction='below')])
        self.assertEqual(out['governing_criteria'], ['rise','fall'])
        self.assertEqual(out['governing_time'],1)
        self.assertEqual(out['inter_criterion_gaps'][0]['second_minus_first'],0)
        out = await self.crossings('t,a\n0,0\n1,4\n2,2\n',[dict(criterion_id='exact',column='a',threshold=4)])
        self.assertEqual(out['governing_time'],1)

    async def test_censored_and_unreached(self) -> None:
        out = await self.crossings('t,a,b\n5,8,0\n7,9,2\n', [dict(criterion_id='early',column='a',threshold=8),dict(criterion_id='late',column='b',threshold=4)])
        self.assertEqual(out['governing_status'],'left_censored')
        self.assertIsNone(out['governing_time'])
        self.assertEqual(out['criteria'][0]['observed_at_or_before'],5)
        self.assertEqual(out['criteria'][1]['status'],'not_reached')
        out = await self.crossings('t,a\n0,0\n1,1\n',[dict(criterion_id='late',column='a',threshold=4)])
        self.assertEqual(out['governing_status'],'not_reached')

    async def test_bad_csv_is_rejected_even_after_event(self) -> None:
        args = dict(path='series',time_column='t',time_unit='min',value_unit='C',criteria=[dict(criterion_id='a',column='a',threshold=1)])
        for text in ['t,a\n0,0\n1,2\n1,3\n','t,a\n0,0\n1,NaN\n','t,a,a\n0,0,0\n1,2,2\n','t,a\n0,0\n1,2,3\n','t,a\n0,0\n1,2\n2,\n', 't,a\n0,0\n']:
            self.session.files['series'] = text.encode()
            self.assertFalse((await self.executor.execute('analyze_threshold_crossings',args)).ok,text)
        self.session.files['series'] = b'x'*(1024*1024+1)
        self.assertFalse((await self.executor.execute('analyze_threshold_crossings',args)).ok)

    async def test_validation_signed_error_rss_and_grid(self) -> None:
        out = await self.call('calculate_validation_error',simulation=140,experiment=123,unit='min',acceptance_percent=10,
                              uncertainty_components=[dict(name='numerical',magnitude=3),dict(name='experimental',magnitude=4)],independence='confirmed')
        self.assertEqual(out['E'],17);self.assertEqual(out['u_val'],5)
        self.assertEqual(out['acceptance_limit'],12.3)
        self.assertEqual(out['primary_prediction_interval'],[110.7,135.3])
        self.assertEqual(out['representable_prediction_interval'],[111,135])
        self.assertFalse(out['primary_pass']);self.assertFalse(out['within_uncertainty'])

    async def test_validation_boundary_no_rounded_false_pass_and_independence(self) -> None:
        base=dict(experiment=123,unit='min',acceptance_percent=10,uncertainty_components=[dict(name='a',magnitude=3),dict(name='b',magnitude=4)])
        out=await self.call('calculate_validation_error',**base,simulation=110.7,independence='unknown')
        self.assertTrue(out['primary_pass']);self.assertEqual(out['E'],-12.3);self.assertEqual(out['uncertainty_comparison_status'],'conditional')
        out=await self.call('calculate_validation_error',**base,simulation=135.31,independence='not_independent')
        self.assertFalse(out['primary_pass']);self.assertIsNone(out['u_val']);self.assertIsNone(out['within_uncertainty'])
        out=await self.call('calculate_validation_error',**base,simulation=128,independence='confirmed')
        self.assertTrue(out['within_uncertainty'])
        base['experiment']=0
        self.assertFalse((await self.executor.execute('calculate_validation_error',dict(**base,simulation=1,independence='confirmed'))).ok)
