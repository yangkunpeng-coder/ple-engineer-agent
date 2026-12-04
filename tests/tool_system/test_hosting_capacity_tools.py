from support import expect_dict
import json
import unittest
from datetime import date

from tool_system.schema import build_spec
from tool_system.types import ToolResult
from tools.engineering.hosting_capacity import (CapacityReference, QueueCapacityRecord,
                                                reconcile_feeder_capacity)


class HostingCapacityTests(unittest.TestCase):
    def rec(self, project, when, capacity, **kwargs):
        return QueueCapacityRecord.model_validate(dict(project_id=project, feeder='F1', queue_date=when,
                                         capacity=capacity, source='Queue row '+project) | kwargs)

    def run_calc(self, records: list[QueueCapacityRecord], *, published_capacity: str = '5 MW',
                 requested_capacity: str = '3500 kW', queue_snapshot_date: date = date(2025, 1, 1),
                 snapshot_complete: bool = True, reference: CapacityReference | None = None,
                 offset: int = 0, limit: int = 20) -> dict | ToolResult:
        return reconcile_feeder_capacity(
            feeder='F1', published_capacity=published_capacity, publication_date=date(2024, 1, 1),
            publication_source='Map front matter and row', requested_capacity=requested_capacity,
            queue_snapshot_date=queue_snapshot_date, review_date=date(2025, 1, 1), records=records,
            snapshot_complete=snapshot_complete, reference=reference, offset=offset, limit=limit)

    def test_mixed_units_and_historical_reference(self) -> None:
        rows = [self.rec('old', date(2023, 9, 1), '2 MW'),
                self.rec('first', date(2024, 2, 1), '1250 kW'),
                self.rec('second', date(2024, 10, 1), '0.75 MW'),
                self.rec('elsewhere', date(2024, 11, 1), '15 MW', feeder='F2')]
        ref = CapacityReference(as_of=date(2024, 6, 1), capacity='3.75 MW', source='Interim study')
        a = expect_dict(self.run_calc(rows, reference=ref))
        self.assertEqual(a['post_publication_deduction_mw'], 2)
        self.assertEqual(a['interim_arithmetic_headroom_mw'], 3)
        self.assertEqual(a['interim_minus_request_mw'], -.5)
        self.assertFalse(a['request_within_arithmetic_headroom'])
        self.assertTrue(a['accounting_inputs_complete'])
        self.assertEqual(a['other_feeder_records'], 1)
        self.assertEqual(a['counts'], {'pre_publication_not_deducted':1, 'post_publication_deducted':2})
        h = a['historical_comparison']
        self.assertEqual(h['implied_minus_recorded_mw'], 0)
        self.assertEqual(h['later_surviving_additions_mw'], .75)
        self.assertEqual(h['recorded_interim_less_later_additions_mw'], 3)
        h = expect_dict(self.run_calc(rows, reference=ref.model_copy(update={'capacity':'4 MW'})))['historical_comparison']
        self.assertEqual(h['implied_minus_recorded_mw'], -.25)

    def test_unresolved_and_stale_evidence(self) -> None:
        rows = [self.rec('same', date(2024,1,1),'1 MW'), self.rec('unknown',None,'1 MW'),
                self.rec('future',date(2025,2,1),'1 MW'), self.rec('no_size',date(2024,2,1),None),
                self.rec('zero',date(2024,3,1),'0 kW'),
                self.rec('unclear',date(2024,4,1),'1 MW',accounting='unresolved',reason='Category unconfirmed'),
                self.rec('excluded',date(2024,5,1),'1 MW',accounting='exclude',reason='Documented exclusion')]
        a = expect_dict(self.run_calc(rows))
        self.assertEqual(a['unresolved_records'],6)
        self.assertFalse(a['accounting_inputs_complete'])
        self.assertEqual(a['post_publication_deduction_mw'],0)
        self.assertEqual(a['counts']['explicitly_excluded'],1)
        a = expect_dict(self.run_calc([],queue_snapshot_date=date(2024,12,31)))
        self.assertFalse(a['accounting_inputs_complete'])
        self.assertEqual(a['snapshot_age_days_at_review'],1)
        self.assertFalse(expect_dict(self.run_calc([],snapshot_complete=False))['accounting_inputs_complete'])

    def test_invalid_and_signed_headroom(self) -> None:
        r = self.rec('a',date(2024,4,1),'6 MW')
        a = expect_dict(self.run_calc([r])); self.assertEqual(a['interim_arithmetic_headroom_mw'],-1)
        self.assertIsInstance(self.run_calc([r], published_capacity='5000'), ToolResult)
        self.assertIsInstance(self.run_calc([r], requested_capacity='-1 MW'), ToolResult)
        self.assertIsInstance(self.run_calc([r], requested_capacity='0 MW'), ToolResult)
        self.assertIsInstance(self.run_calc([r], queue_snapshot_date=date(2025,1,2)), ToolResult)
        old = CapacityReference(as_of=date(2023,1,1), capacity='1 MW', source='Old')
        self.assertIsInstance(self.run_calc([r], reference=old), ToolResult)
        self.assertIsInstance(self.run_calc([r], offset=2), ToolResult)
        self.assertIsInstance(self.run_calc([r,r]),ToolResult)
        self.assertIsInstance(self.run_calc([r.model_copy(update={'capacity':'1 mW'})]),ToolResult)
        self.assertIsInstance(self.run_calc([r.model_copy(update={'accounting':'exclude'})]),ToolResult)
        self.assertTrue(expect_dict(self.run_calc([r.model_copy(update={'capacity':'1500 kW'})]))['request_within_arithmetic_headroom'])

    def test_pagination_and_schema(self) -> None:
        records = [self.rec(str(i),date(2024,4,1),'1 kW',source='X'*240,reason='Y'*240) for i in range(100)]
        offset=0; seen=[]
        while offset is not None:
            a=expect_dict(self.run_calc(records,offset=offset,limit=30))
            self.assertEqual(a['post_publication_deduction_mw'],.1)
            self.assertLess(len(json.dumps(a)),18000)
            seen.extend(r['project_id'] for r in a['records']); offset=a['next_offset']
        self.assertEqual(seen,[str(i) for i in range(100)])
        spec=build_spec(reconcile_feeder_capacity)
        model = spec.input_model
        assert model is not None
        parsed=model.model_validate_json(json.dumps(dict(feeder='F1',published_capacity='1 MW',publication_date='2024-01-01',publication_source='Map',requested_capacity='1 MW',queue_snapshot_date='2025-01-01',review_date='2025-01-01',records=[])),strict=True)
        self.assertEqual(parsed.model_dump()["publication_date"],date(2024,1,1))
        self.assertFalse(parsed.model_dump()["snapshot_complete"])
