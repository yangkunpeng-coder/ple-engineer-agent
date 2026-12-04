from support import active_sheet
from support import SessionStub, expect_dict
import asyncio
from datetime import date
import io
import json
import unittest
from openpyxl import Workbook
from tool_system.types import ToolContext, ToolResult
from tools.verification.catalog_membership import CatalogBody, CatalogEdition, InstalledEquipment, audit_catalog_membership


class Session(SessionStub):
    def __init__(self, files) -> None: self.files = files
    async def read_file(self, path: str, /) -> bytes: return self.files[path]


def workbook(rows):
    w=Workbook(); s=active_sheet(w); s.title='Formal'; s.append(['Make','Model','FW','Date'])
    for r in rows: s.append(r)
    w.create_sheet('Notes').append(['Retired model A-OLD still referenced here'])
    b=io.BytesIO(); w.save(b); w.close(); return b.getvalue()


class CatalogMembershipTests(unittest.TestCase):
    def setUp(self) -> None:
        rows=[('Acme','A-1','F1','2024-01-01'),('Acme','A-10','F1','2024-01-01'),
              ('Acme','A-FUT','F1','2025-12-01'),('Acme','A-DUP','F1','2024-01-01'),
              ('Acme','A-DUP','F2','2024-01-01'),('Acme','A-NOFW',None,'2024-01-01')]
        old=[('Acme','A-OLD','F1','10/31/2024'),('Acme','A-1','F1','2024-01-01')]
        self.session=Session({'cur':workbook(rows),'old':workbook(old)})
        self.ctx=ToolContext(self.session)
        body=CatalogBody(sheet='Formal',end_row=7,manufacturer_column='Make',model_column='Model',firmware_column='FW',effective_date_column='Date')
        self.cur=CatalogEdition(path='cur',edition='E2',effective_on=date(2025,4,30),bodies=[body],complete=True)
        self.old=CatalogEdition(path='old',edition='E1',effective_on=date(2024,10,31),bodies=[body.model_copy(update={'end_row':3})],complete=True)
        self.asof=date(2025,7,14)

    def eq(self,model,**kw):
        return InstalledEquipment.model_validate(dict(id=model,manufacturer='Acme',model=model,firmware='F1',source='field record p1',installed_identity_confirmed=True)|kw)

    def audit(self, equipment: list[InstalledEquipment], *, current: CatalogEdition | None = None,
              previous: CatalogEdition | None = None, as_of: date | None = None,
              current_edition_confirmed: bool = True, offset: int = 0, limit: int = 10) -> dict | ToolResult:
        return asyncio.run(audit_catalog_membership(
            current=current if current is not None else self.cur,
            previous=previous if previous is not None else self.old,
            equipment=equipment, as_of=as_of if as_of is not None else self.asof,
            context=self.ctx, current_edition_confirmed=current_edition_confirmed, offset=offset, limit=limit))

    def test_current_historical_and_literal_match(self) -> None:
        r=expect_dict(self.audit([self.eq('A-1'),self.eq('A-OLD'),self.eq('A'),self.eq('A-FUT')]))
        self.assertEqual(r['counts'],{'carried_model':1,'not_carried_model':3})
        a,b,c,d=r['records']; self.assertEqual(a['current']['matched_row']['model_cell'],'B2')
        self.assertEqual(b['current']['status'],'absent'); self.assertEqual(b['previous']['status'],'make_model_match')
        self.assertEqual(c['current']['model_rows'],0); self.assertEqual(d['current']['status'],'future_only')
        self.assertEqual(r['current_rows_scanned'],6)

    def test_identity_and_firmware_are_independent(self) -> None:
        r=expect_dict(self.audit([self.eq('A-1',manufacturer='Other'),self.eq('A-1',id='no maker',manufacturer=None),
                      self.eq('A-1',id='wrong fw',firmware='F9'),self.eq('A-DUP',firmware=None),
                      self.eq('A-DUP',id='exact fw',firmware='F2'),self.eq('A-NOFW')]))['records']
        self.assertEqual([a['current']['status'] for a in r],['manufacturer_mismatch','model_only','make_model_match','ambiguous','make_model_match','make_model_match'])
        self.assertEqual([a['current']['firmware_status'] for a in r],['unverified','matched','mismatch','not_supplied','matched','unverified'])
        self.assertEqual(r[2]['carriage'],'carried_model'); self.assertEqual(r[4]['current']['matched_row']['row'],6)
        self.assertEqual(r[0]['carriage'],'unconfirmed')

    def test_evidence_and_pagination(self) -> None:
        a=self.eq('A-1'); b=self.eq('A-OLD'); c=self.eq('A-10',installed_identity_confirmed=False)
        self.assertEqual(expect_dict(self.audit([a,b,c],current_edition_confirmed=False))['counts'],{'unconfirmed':3})
        self.assertEqual(expect_dict(self.audit([b],current=self.cur.model_copy(update={'complete':False})))['counts'],{'unconfirmed':1})
        p=expect_dict(self.audit([a,b,c],limit=1)); self.assertEqual(p['next_offset'],1)
        q=expect_dict(self.audit([a,b,c],offset=1)); self.assertEqual(q['counts'],p['counts']); self.assertIsNone(q['next_offset'])
        self.assertEqual(q['records'][-1]['carriage'],'unconfirmed'); self.assertLess(len(json.dumps(q)),18000)

    def test_invalid_inputs(self) -> None:
        a=self.eq('A-1')
        self.assertIsInstance(self.audit([a,a]),ToolResult)
        self.assertIsInstance(self.audit([a],as_of=date(2025,1,1)),ToolResult)
        self.assertIsInstance(self.audit([a],previous=self.cur),ToolResult)
        self.assertIsInstance(self.audit([a],offset=2),ToolResult)
        wrong=self.cur.bodies[0].model_copy(update={'model_column':'Nonexistent'})
        self.assertIsInstance(self.audit([a],current=self.cur.model_copy(update={'bodies':[wrong]})),ToolResult)
        self.session.files['cur']=workbook([('Acme','=1+1','F1','2024-01-01')]*6)
        self.assertIsInstance(self.audit([a]),ToolResult)
