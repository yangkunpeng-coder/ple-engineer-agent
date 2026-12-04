"""Independent synthetic estimate arithmetic and registration tests."""
from support import SessionStub
from support import RawToolArgs
import json
import unittest
from decimal import Decimal

from tool_system.executor import ToolExecutor
from tool_system.loader import load_python_tools
from tool_system.registry import ToolRegistry
from tool_system.types import ToolContext


class Session(SessionStub):
    async def log(self, text: str, /) -> None:
        pass


def original(item, qty, price, unit='EA', **extra):
    return dict(item=item, quantity=str(qty), unit_price=str(price), unit=unit, **extra)


def revised(code, qty=None, unit='EA'):
    return dict(schedule_code=code, quantity=None if qty is None else str(qty), unit=unit, source='Plan A / takeoff')


def group(gid, old, *new) -> RawToolArgs:
    return dict(group_id=gid, original=old, revised=list(new))


def rate(code, price=None, unit='EA'):
    return dict(code=code, unit=unit, kind='actual' if price is None else 'fixed', unit_price=None if price is None else str(price), source='Schedule 1')


class EstimatingTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self) -> None:
        registry = ToolRegistry()
        load_python_tools(registry, ('tools.engineering.estimating',))
        self.executor = ToolExecutor(registry, ToolContext(Session()))

    async def call(self, name, **kwargs):
        result = await self.executor.execute(name, kwargs)
        self.assertTrue(result.ok, result.content)
        return json.loads(result.content)

    async def reject(self, name, **kwargs):
        self.assertFalse((await self.executor.execute(name, kwargs)).ok)

    async def test_reach_lengths_rounding_and_discrepancy(self) -> None:
        reaches=[dict(reach_id='A',group='pipe',source='Plan 1',alignment='main',start='0+98.20',end='1+01.10',measured_length='2.85'),
                 dict(reach_id='B',group='pipe',source='Plan 1',alignment='main',start='1+01.10',end='1+04.20')]
        out=await self.call('summarize_reach_lengths',reaches=reaches)
        self.assertEqual(Decimal(out['raw_total']),Decimal('5.95'))
        self.assertEqual(Decimal(out['payable_total']),6)
        self.assertEqual(out['discrepancy_count'],1)
        out=await self.call('summarize_reach_lengths',reaches=reaches,rounding='reach',length_source='station',detail_limit=1)
        self.assertEqual(Decimal(out['payable_total']),7)
        self.assertTrue(out['details_truncated'])
        await self.reject('summarize_reach_lengths',reaches=[*reaches, dict(reaches[0], reach_id='C')])
        await self.reject('summarize_reach_lengths',reaches=[dict(reaches[0],start='0+100')])
        await self.reject('summarize_reach_lengths',reaches=[dict(reaches[0],alignment=None)])

    async def test_reconciliation_split_actual_unmatched_and_omission(self) -> None:
        groups=[group('split',original('A',3,10),revised('X',2),revised('Y',1)),
                group('actual',original('B',1,12,carried_amount='13.50'),revised('Z',2)),
                group('unmatched',original('C',1,9),revised(None,4)),
                group('new',None,revised('X',2)),
                group('no-dimension',original('D',2,10),revised('Y'))]
        schedule=[rate('X','12.25'),rate('Y',20),rate('Z')]
        out=await self.call('reconcile_estimate_items',groups=groups,schedule=schedule,expected_original_subtotal='72.50')
        self.assertEqual(Decimal(out['original_subtotal']),Decimal('72.50'))
        self.assertEqual(Decimal(out['revised_priced_subtotal']),Decimal('131.50'))
        self.assertEqual(Decimal(out['delta']),59)
        self.assertEqual(out['actual_count'],1)
        self.assertEqual(out['unmatched_count'],1)
        self.assertTrue(out['baseline_matches'])
        self.assertTrue(out['provisional'])
        self.assertEqual(Decimal(out['details'][1]['revised'][0]['amount']),Decimal('13.50'))
        self.assertIsNone(out['details'][2]['revised'][0]['unit_price'])
        out=await self.call('reconcile_estimate_items',groups=groups,schedule=schedule,detail_offset=2,detail_limit=1)
        self.assertEqual(out['details'][0]['group_id'],'unmatched')
        self.assertEqual(out['next_offset'],3)
        self.assertEqual(Decimal(out['revised_priced_subtotal']),Decimal('131.50'))

    async def test_missing_price_is_not_zero_price(self) -> None:
        groups=[group('new',None,revised(None,4)),group('new_actual',None,revised('Z',1))]
        out=await self.call('reconcile_estimate_items',groups=groups,schedule=[rate('Z')],expected_original_subtotal='0')
        self.assertEqual(out['unpriced_new_count'],2)
        self.assertIsNone(out['details'][0]['revised'][0]['amount'])
        self.assertTrue(out['provisional'])
        self.assertEqual(Decimal(out['revised_priced_subtotal']),0)

    async def test_reconciliation_rejects_ambiguous_inputs(self) -> None:
        schedule=[rate('X',12),rate('Z')]
        for groups in ([group('g',original('A',1,2),revised('missing'))],
                       [group('g',original('A',1,2),revised('X',1,'LF'))],
                       [group('g',None,revised('X'))],
                       [group('g',original('A',1,2),revised('Z',1),revised('X',1))],
                       [group('g',original('A',1,2),revised('X')),group('h',original('A',1,2),revised('X'))]):
            await self.reject('reconcile_estimate_items',groups=groups,schedule=schedule)
        out=await self.call('reconcile_estimate_items',groups=[group('g',original('A','2.5','1.01'),revised('X'))],schedule=[rate('X','1.02')],extension_rounding='cent',expected_original_subtotal='2.53')
        self.assertTrue(out['baseline_matches'])
        self.assertEqual(Decimal(out['revised_priced_subtotal']),Decimal('2.55'))
        self.assertFalse(out['provisional'])

    async def test_paging_respects_output_budget(self) -> None:
        reaches=[dict(reach_id=str(i),group='pipe',source='S'*240,measured_length='1.2') for i in range(100)]
        out=await self.call('summarize_reach_lengths',reaches=reaches,detail_limit=100)
        self.assertLess(len(json.dumps(out,ensure_ascii=False)),18000)
        self.assertTrue(out['details_truncated'])
        self.assertEqual(Decimal(out['payable_total']),120)
        offset=out['next_offset']
        self.assertIsNotNone(offset)
        next_page=await self.call('summarize_reach_lengths',reaches=reaches,detail_offset=offset,detail_limit=100)
        self.assertEqual(next_page['reach_details'][0]['reach_id'],str(offset))
        schedule=[rate('X',10)]
        groups=[group(str(i),original(str(i),1,10),revised('X')) for i in range(100)]
        for g in groups:
            g['revised'][0]['source']='A'*240
        out=await self.call('reconcile_estimate_items',groups=groups,schedule=schedule,detail_limit=30)
        self.assertLess(len(json.dumps(out,ensure_ascii=False)),18000)
        self.assertEqual(Decimal(out['revised_priced_subtotal']),1000)
        self.assertIsNotNone(out['next_offset'])

    async def test_bond_allowance_modes_and_rounding(self) -> None:
        args=dict(original_construction_subtotal='8100.25',original_scope_subtotal='1000',revised_scope_subtotal='1200.50',
                  allowances=[dict(name='fixed',mode='fixed',amount='500',source='Agreement'),
                              dict(name='percent',mode='percent',percent='10',source='Schedule'),
                              dict(name='owner',mode='excluded',source='Owner agreement')],reported_original_bond='10000')
        out=await self.call('calculate_revised_bond',**args)
        self.assertTrue(out['baseline_matches'])
        self.assertEqual(Decimal(out['revised_construction_subtotal']),Decimal('8300.75'))
        self.assertEqual(Decimal(out['revised_unrounded_bond']),Decimal('9630.825'))
        self.assertEqual(Decimal(out['revised_rounded_bond']),10000)
        out=await self.call('calculate_revised_bond',original_construction_subtotal='2000',original_scope_subtotal='1000',revised_scope_subtotal='1000',allowances=[])
        self.assertEqual(Decimal(out['revised_rounded_bond']),2000)
        await self.reject('calculate_revised_bond',**(args | {'rounding_increment':'0'}))
        await self.reject('calculate_revised_bond',**(args | {'allowances':[dict(name='a',mode='excluded',amount='1',source='x')]}))


if __name__=='__main__':
    unittest.main()
