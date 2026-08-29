"""飞书新闻要闻构建/发送测试（mock lark 解析，不发真实消息）。"""
from unittest.mock import patch

from django.test import TestCase, override_settings
from django.utils import timezone
from myapp.models import NewsItem
from myapp.services.feishu import build_news_digest_report, push_news_digest


class NewsDigestReportTest(TestCase):
    def test_build_contains_titles_and_source(self):
        NewsItem.objects.create(title='要闻标题', content='', source_url='https://a.com/1',
                                source_name='36氪', ai_importance=9, is_digest=True,
                                published_at=timezone.now())
        report = build_news_digest_report()
        self.assertIn('📰 每日要闻', report)
        self.assertIn('要闻标题', report)
        self.assertIn('36氪', report)

    def test_empty_when_no_digest(self):
        report = build_news_digest_report()
        self.assertIn('暂无要闻', report)

    @override_settings(FEISHU_USER_ID='')
    def test_push_skips_without_user(self):
        self.assertIn('未配置 FEISHU_USER_ID', push_news_digest())

    @override_settings(FEISHU_USER_ID='ou_123')
    @patch('myapp.services.feishu._post_message',
           return_value=(False, '飞书推送失败: 网络错误', None))
    def test_push_send_failure_returns_status(self, *_):
        # 发送失败时给出明确状态，不抛异常
        self.assertIn('飞书推送失败', push_news_digest())
