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
                         'get_trend_overview', 'trigger_refresh', 'push_feishu'):
            self.assertIn(required, names)
        self.assertEqual(get_tool('query_hot_topics').name, 'query_hot_topics')
        self.assertIsNone(get_tool('no_such_tool'))

    def test_risk_levels(self):
        # 查询只读自动执行；写操作需确认（类 Claude 审批）
        self.assertEqual(get_tool_risk('query_hot_topics'), 'read')
        self.assertEqual(get_tool_risk('get_trend_overview'), 'read')
        self.assertEqual(get_tool_risk('trigger_refresh'), 'confirm_write')
        self.assertEqual(get_tool_risk('push_feishu'), 'confirm_write')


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


class GetRisingTopicsToolTest(TestCase):
    def test_days_threaded_as_window_hours(self):
        """days 必须转换为小时并透传给 detect_rising_topics，不能丢弃。"""
        with patch('myapp.services.ai_agent.tools.ingest.detect_rising_topics',
                   return_value=[]) as m:
            get_tool('get_rising_topics').invoke({'days': 3, 'top_n': 5})
        m.assert_called_once_with(window_hours=72, top_n=5)
