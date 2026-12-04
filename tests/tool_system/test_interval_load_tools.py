from support import active_sheet
from support import SessionStub, expect_dict
import asyncio
from datetime import date, datetime, timedelta
import io
import json
import unittest
from typing import Literal

from openpyxl import Workbook
from tool_system.schema import build_spec
from tool_system.types import ToolContext, ToolResult
from tools.engineering.interval_load import LoadExclusion, audit_interval_load_window


class Session(SessionStub):
    def __init__(self, data) -> None: self.data=data
    async def read_file(self, path: str, /) -> bytes: return self.data


class IntervalLoadTests(unittest.TestCase):
    def rows(self) -> list[tuple[datetime, int | float | str | None]]:
        start=datetime(2025,2,1)
        rows: list[tuple[datetime, int | float | str | None]] = [(start+timedelta(minutes=15*i), 3000) for i in range(28*96)]
        rows[4]=(rows[4][0],100)
        rows[40]=(rows[40][0],2200)
        rows[64]=(rows[64][0],1900)
        return rows

    def run_calc(self, rows: list[tuple[datetime, int | float | str | None]] | None = None, *,
                 requested_kw: float = 2000, sheet: str = 'Meter',
                 cadence_minutes: int = 15, window_end: str = '16:00',
                 load_unit: Literal['kW', 'MW'] = 'kW', include_end: bool = True,
                 exclusions: list[LoadExclusion] | None = None, exclusions_reviewed: bool = True,
                 allow_shorter_period: bool = False, availability_confirmed: bool = False) -> dict | ToolResult:
        w=Workbook(); s=active_sheet(w);s.title='Meter';s.append(['Local clock','Load'])
        for row in self.rows() if rows is None else rows:s.append(row)
        b=io.BytesIO();w.save(b);w.close()
        return asyncio.run(audit_interval_load_window(
            path='test.xlsx', sheet=sheet, review_date=date(2025,3,14), requested_kw=requested_kw,
            context=ToolContext(Session(b.getvalue())), months=1, cadence_minutes=cadence_minutes,
            window_end=window_end, load_unit=load_unit, include_end=include_end, exclusions=exclusions,
            exclusions_reviewed=exclusions_reviewed, allow_shorter_period=allow_shorter_period,
            availability_confirmed=availability_confirmed))

    def test_complete_month_boundary_and_separate_overnight(self) -> None:
        a=expect_dict(self.run_calc());self.assertTrue(a['target_complete']);self.assertEqual(a['target_expected_intervals'],2688)
        self.assertEqual(a['evaluated_window_intervals'],700);self.assertEqual(a['minimum_window_kw'],1900)
        self.assertEqual(a['minimum_locations'],[{'timestamp':'2025-02-01T16:00:00','cell':'B66'}])
        self.assertEqual(a['all_clock_minimum_after_exclusions']['kw'],100);self.assertEqual(a['screen_status'],'fail')
        b=expect_dict(self.run_calc(include_end=False));self.assertEqual(b['evaluated_window_intervals'],672)
        self.assertEqual(b['minimum_window_kw'],2200);self.assertEqual(b['screen_status'],'pass')
        self.assertEqual(expect_dict(self.run_calc(requested_kw=1900))['screen_status'],'pass')
        self.assertEqual(expect_dict(self.run_calc(exclusions_reviewed=False))['screen_status'],'inconclusive')

    def test_documented_exclusions_and_signed_load(self) -> None:
        x=LoadExclusion(start=datetime(2025,2,1,16),end=datetime(2025,2,1,16,15),reason='Transfer',source='Log 1')
        a=expect_dict(self.run_calc(exclusions=[x]));self.assertEqual(a['excluded_window_intervals'],1)
        self.assertEqual(a['evaluated_window_intervals'],699);self.assertEqual(a['screen_status'],'pass')
        self.assertEqual(a['exclusions'][0]['source'],'Log 1')
        self.assertIsInstance(self.run_calc(exclusions=[x,x]),ToolResult)
        rows=self.rows();rows[40]=(rows[40][0],-0.5)
        a=expect_dict(self.run_calc(rows,load_unit='MW'));self.assertEqual(a['minimum_window_kw'],-500)
        self.assertEqual(a['screen_status'],'fail')
        rows=self.rows();rows[64]=(rows[64][0],None)
        self.assertTrue(expect_dict(self.run_calc(rows,exclusions=[x]))['target_complete'])
        self.assertEqual(expect_dict(self.run_calc(rows))['screen_status'],'inconclusive')

    def test_missing_shorter_period_and_formula(self) -> None:
        rows=self.rows()[96:]
        a=expect_dict(self.run_calc(rows));self.assertEqual(a['target_missing_timestamps'],96)
        self.assertEqual(a['screen_status'],'inconclusive');self.assertEqual(a['longest_complete_days'],27)
        a=expect_dict(self.run_calc(rows,allow_shorter_period=True));self.assertTrue(a['shorter_period_used']);self.assertEqual(a['screen_status'],'inconclusive')
        a=expect_dict(self.run_calc(rows,allow_shorter_period=True,availability_confirmed=True))
        self.assertEqual(a['screen_status'],'pass');self.assertEqual(a['selected_start'],'2025-02-02T00:00:00')
        rows=self.rows();rows[40]=(rows[40][0],'=2200')
        a=expect_dict(self.run_calc(rows));self.assertEqual(a['target_invalid_loads'],1);self.assertEqual(a['screen_status'],'inconclusive')
        rows=self.rows();del rows[100];a=expect_dict(self.run_calc(rows))
        self.assertEqual(a['target_missing_timestamps'],1);self.assertEqual(a['longest_complete_days'],26)

    def test_invalid_timestamps_hourly_and_schema(self) -> None:
        rows=self.rows();rows.append(rows[0]);self.assertIsInstance(self.run_calc(rows),ToolResult)
        rows=self.rows();rows[0]=(rows[0][0]+timedelta(minutes=1),100);self.assertIsInstance(self.run_calc(rows),ToolResult)
        self.assertEqual(expect_dict(self.run_calc(self.rows()[::4]))['screen_status'],'inconclusive')
        self.assertIsInstance(self.run_calc(cadence_minutes=7),ToolResult)
        self.assertIsInstance(self.run_calc(window_end='16:05'),ToolResult)
        self.assertIsInstance(self.run_calc(sheet='Wrong'),ToolResult)
        spec=build_spec(audit_interval_load_window)
        model = spec.input_model
        assert model is not None
        args=model.model_validate_json(json.dumps(dict(path='x.xlsx',sheet='Meter',review_date='2025-03-14',requested_kw=2000,exclusions=[dict(start='2025-02-01T16:00:00',end='2025-02-01T16:15:00',reason='Transfer',source='Log')])),strict=True)
        self.assertEqual(args.model_dump()["review_date"],date(2025,3,14));self.assertFalse(args.model_dump()["exclusions_reviewed"])
        self.assertEqual(args.model_dump()["exclusions"][0]["start"],datetime(2025,2,1,16))
