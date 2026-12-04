"""Independent arithmetic and MIME fixture tests; no task-specific answer data."""
from support import SessionStub
import json
import math
import unittest
from email.message import EmailMessage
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


class LandscapeTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self) -> None:
        self.session = Session()
        registry = ToolRegistry()
        load_python_tools(registry, ['tools.document.email_reader','tools.engineering.landscape'])
        self.executor = ToolExecutor(registry, ToolContext(self.session))

    async def call(self, name, **kwargs):
        result = await self.executor.execute(name, kwargs)
        self.assertTrue(result.ok, result.content)
        return json.loads(result.content)

    async def test_email_plain_preferred_and_pagination(self) -> None:
        m = EmailMessage()
        m['From'] = 'sender@example.invalid'
        m['Subject'] = 'Révision'
        text = '中文 café\n' * 80 + '\n> original thread\n'
        m.set_content(text)
        m.add_alternative('<p>Not preferred</p>', subtype='html')
        m.add_attachment(b'secret fixture', maintype='application', subtype='octet-stream', filename='data.bin')
        self.session.files['mail'] = m.as_bytes()
        first = await self.call('read_eml_message', path='mail', max_body_chars=100)
        self.assertEqual(first['headers']['Subject'], 'Révision')
        self.assertEqual(first['body_content_type'], 'text/plain')
        self.assertEqual(first['attachment_count'], 1)
        self.assertEqual(first['attachments'][0]['filename'], 'data.bin')
        self.assertNotIn('secret fixture',json.dumps(first))
        rest = await self.call('read_eml_message', path='mail',body_offset=first['next_body_offset'])
        self.assertEqual(first['body']+rest['body'],text)
        self.assertIsNone(rest['next_body_offset'])

    async def test_email_html_and_bounds(self) -> None:
        m = EmailMessage(); m.set_content('<p>hello</p>',subtype='html')
        self.session.files['mail'] = m.as_bytes()
        out = await self.call('read_eml_message',path='mail')
        self.assertEqual(out['body_content_type'],'text/html')
        self.assertIn('<p>hello</p>',out['body'])
        self.assertFalse((await self.executor.execute('read_eml_message',dict(path='mail',body_offset=1000))).ok)
        self.session.files['mail']=b'x'*(2*1024*1024+1)
        self.assertFalse((await self.executor.execute('read_eml_message',dict(path='mail'))).ok)

    async def test_rounding_per_frontage_and_no_netting(self) -> None:
        f = [dict(frontage_id='a',length=21,spacing=20,eligible_tree_count=1),
             dict(frontage_id='b',length=19,spacing=20,eligible_tree_count=2)]
        out = await self.call('check_frontage_canopy',frontages=f)
        self.assertEqual(out['required_total'],3)
        self.assertEqual(out['eligible_total'],3)
        self.assertEqual(out['additional_trees_required'],1)
        self.assertFalse(out['count_pass']); self.assertIsNone(out['shade_pass'])
        self.assertEqual(out['shade_status'],'not_established')

    async def test_shade_is_independent_and_needs_age(self) -> None:
        f=[dict(frontage_id='a',length=20,spacing=20,eligible_tree_count=1)]
        args=dict(frontages=f,streetscape_area=100,canopy_groups=[dict(group_id='a',count=1,diameter=4)],shade_target_percent=30)
        out=await self.call('check_frontage_canopy',**args,canopy_age_years=15)
        self.assertTrue(out['count_pass']);self.assertFalse(out['shade_pass'])
        self.assertAlmostEqual(out['shade_percent'],4*math.pi)
        self.assertIsNone((await self.call('check_frontage_canopy',**args))['shade_pass'])
        self.assertFalse((await self.executor.execute('check_frontage_canopy',dict(**args,measured_canopy_area=30))).ok)
        out=await self.call('check_frontage_canopy',frontages=f,streetscape_area=100,measured_canopy_area=30,shade_target_percent=30,canopy_age_years=15)
        self.assertTrue(out['shade_pass'])

    async def test_water_components_and_signed_delta(self):
        def scenario(name,count,depth):
            return dict(scenario_id=name,area_items=[dict(item_id='area',area_sf=43560,depth_ft_per_year=depth)],count_items=[dict(item_id='tree',count=count,gallons_per_item_year=1000)])
        a,b=scenario('a',1,1),scenario('b',3,.5)
        out=await self.call('compare_landscape_water_demand',baseline=a,revised=b,annual_limit_acre_feet=.51)
        self.assertAlmostEqual(out['baseline']['total_acre_feet_per_year'],1+1000/325851)
        self.assertAlmostEqual(out['delta_gallons_per_year'],2000-.5*325851)
        self.assertTrue(out['revised_within_limit'])
        self.assertLess(out['percent_change'],0)
        b['count_items'][0]['item_id']='area'
        self.assertFalse((await self.executor.execute('compare_landscape_water_demand',dict(baseline=a,revised=b))).ok)

    async def test_water_zero_baseline_and_missing_limit(self) -> None:
        a=dict(scenario_id='a',count_items=[dict(item_id='a',count=0,gallons_per_item_year=100)])
        b=dict(scenario_id='b',count_items=[dict(item_id='a',count=1,gallons_per_item_year=100)])
        out=await self.call('compare_landscape_water_demand',baseline=a,revised=b)
        self.assertIsNone(out['percent_change']); self.assertIsNone(out['revised_within_limit'])
        self.assertAlmostEqual(out['delta_gallons_per_year'],100)
