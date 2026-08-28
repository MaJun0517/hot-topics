"""AI 工具注册与核心工具测试"""
from unittest.mock import patch

from django.contrib.auth.models import User
from django.test import TestCase
from myapp.models import Platform, HotArticle
from myapp.services.ai_agent.tool_registry import get_tool, get_tool_risk, TOOLS


class ToolRegistryTest(TestCase):
    def test_tools_registered(self):
        names = {t.name for t in TOOLS}
        for required in ('query_hot_topics', 'get_rising_topics', 'get_collection_status',
                         'get_trend_overview', 'trigger_refresh', 'push_feishu', 'semantic_search'):
            self.assertIn(required, names)
        self.assertEqual(get_tool('query_hot_topics').name, 'query_hot_topics')
        self.assertIsNone(get_tool('no_such_tool'))

    def test_risk_levels(self):
        # 查询只读自动执行；写操作需确认（类 Claude 审批）
        self.assertEqual(get_tool_risk('query_hot_topics'), 'read')
        self.assertEqual(get_tool_risk('get_trend_overview'), 'read')
        self.assertEqual(get_tool_risk('semantic_search'), 'read')
        self.assertEqual(get_tool_risk('trigger_refresh'), 'confirm_write')
        self.assertEqual(get_tool_risk('push_feishu'), 'confirm_write')
        # fail-closed：未登记的工具默认按写操作要求确认，防新增写工具漏登记静默执行
        self.assertEqual(get_tool_risk('some_future_write_tool'), 'confirm_write')


class QueryHotTopicsToolTest(TestCase):
    def setUp(self):
        self.p = Platform.objects.create(name='微博', slug='weibo', color='#111', icon='1')
        for i, heat in enumerate([300, 200, 100]):
            HotArticle.objects.create(title=f'话题{i}', summary='', source_url=f'https://x.com/{i}',
                                      platform=self.p, heat_score=heat, published_at='2026-08-01T00:00:00Z')

    def test_query_filters_by_platform(self):
        tool = get_tool('query_hot_topics')
        result = tool.invoke({'platform': 'weibo'})
        self.assertEqual(result['count'], 3)
        self.assertEqual(result['items'][0]['title'], '话题0')

    def test_query_heat_min(self):
        result = get_tool('query_hot_topics').invoke({'heat_min': 150})
        self.assertEqual(result['count'], 2)

    def test_invalid_sort_falls_back(self):
        # 非法 sort 字段不崩溃，兜底按 heat_score 排序（防止 FieldError 整轮报错）
        result = get_tool('query_hot_topics').invoke({'sort': 'does_not_exist'})
        self.assertEqual(result['count'], 3)
        self.assertEqual(result['items'][0]['title'], '话题0')  # 仍按热度降序

    def test_page_size_capped(self):
        result = get_tool('query_hot_topics').invoke({'page_size': 999999})
        self.assertLessEqual(len(result['items']), 100)

    def test_returns_last_collected_at(self):
        result = get_tool('query_hot_topics').invoke({'platform': 'weibo'})
        self.assertIn('last_collected_at', result)


class SourceFreshnessTest(TestCase):
    """源级时效回归：有 Source 数据时 last_collected_at 必须直接返回 ISO 字符串，
    不能对字符串二次 .isoformat() 崩溃（真实库有数据时才会触发，空库不触发）。"""

    def setUp(self):
        from django.utils import timezone
        from myapp.models import Source
        self.p = Platform.objects.create(name='微博', slug='weibo', color='#111', icon='1')
        Source.objects.create(name='微博热搜', slug='weibo-hot', source_type='hotlist_page',
                              platform=self.p, is_active=True,
                              last_collected_at=timezone.now())
        HotArticle.objects.create(title='话题0', summary='', source_url='https://x.com/0',
                                  platform=self.p, heat_score=300, published_at='2026-08-01T00:00:00Z')

    def test_query_hot_topics_returns_source_freshness_string(self):
        result = get_tool('query_hot_topics').invoke({'platform': 'weibo'})
        self.assertEqual(result['count'], 1)
        # 源级最近采集时间已由 _source_freshness 序列化为 ISO 字符串，直接返回不再 isoformat
        self.assertIsInstance(result['last_collected_at'], str)
        self.assertIn('T', result['last_collected_at'])

    def test_news_tools_return_string_freshness(self):
        from django.utils import timezone
        from myapp.models import NewsItem, Source
        pn = Platform.objects.create(name='新闻', slug='news-cat', color='#111', icon='1', category='news')
        Source.objects.create(name='央视', slug='cctv', source_type='rss',
                              platform=pn, is_active=True, last_collected_at=timezone.now())
        NewsItem.objects.create(title='要闻', source_name='央视', source_url='https://x.com/n',
                                published_at='2026-08-01T00:00:00Z', is_digest=True)
        # query_news / get_news_digest 同样不崩溃且返回 ISO 字符串
        for tool_name in ('query_news', 'get_news_digest'):
            result = get_tool(tool_name).invoke({})
            self.assertIsInstance(result['last_collected_at'], str, tool_name)


class GetRisingTopicsToolTest(TestCase):
    def test_days_threaded_as_window_hours(self):
        """days 必须转换为小时并透传给 detect_rising_topics，不能丢弃。"""
        with patch('myapp.services.ai_agent.tools.ingest.detect_rising_topics',
                   return_value=[]) as m:
            get_tool('get_rising_topics').invoke({'days': 3, 'top_n': 5})
        m.assert_called_once_with(window_hours=72, top_n=5)


class ToolSignatureConsistencyTest(TestCase):
    """注册层（@tool 包装）与实现层签名必须一致，防实现层加参漏改注册层导致 schema 漂移。"""

    def test_all_tool_signatures_match_impl(self):
        import inspect
        from myapp.services.ai_agent import chart as chart_mod
        from myapp.services.ai_agent import report as report_mod
        from myapp.services.ai_agent import tools as tools_mod

        impl_mods = {'generate_chart': chart_mod, 'export_report': report_mod}
        for t in TOOLS:
            mod = impl_mods.get(t.name, tools_mod)
            impl = getattr(mod, t.name, None)
            self.assertIsNotNone(impl, f'{t.name} 实现缺失')
            func = getattr(t, 'func', None)
            self.assertIsNotNone(func, f'{t.name} 无 .func 包装')
            reg_sig = set(inspect.signature(func).parameters)
            impl_sig = set(inspect.signature(impl).parameters)
            self.assertEqual(reg_sig, impl_sig,
                             f'{t.name} 注册层/实现层签名不一致：{reg_sig} vs {impl_sig}')
