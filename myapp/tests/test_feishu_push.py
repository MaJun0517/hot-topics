"""飞书推送（Card 2.0 卡片 + PushRecord 落库 + API 端点）测试。

发送层 mock（_resolve_lark / _send_card），不发真实消息。
"""
import json
from unittest.mock import patch

from django.test import TestCase, override_settings
from django.utils import timezone

from myapp.models import HotArticle, NewsItem, Platform, PushRecord, TrendAnalysis
from myapp.services.feishu import (
    PUSH_SUCCESS_PREFIX,
    build_news_digest_card,
    build_report_card,
    do_push,
)


def _make_platform(slug='weibo', name='微博', icon='💬'):
    return Platform.objects.create(slug=slug, name=name, icon=icon, category='hot', is_active=True)


class CardBuildTest(TestCase):
    def setUp(self):
        p = _make_platform()
        HotArticle.objects.create(
            platform=p, title='测试热点', source_url='https://weibo.com/x',
            heat_score=50000, hot_level=5, published_at=timezone.now(),
        )
        # AI 分析依赖最新 TrendAnalysis 快照（hot 与 news 分开，验证两卡不重复）
        TrendAnalysis.objects.create(
            generated_at=timezone.now(),
            payload={'trend_insight': {
                'hot': {'points': [{'label': '共同焦点', 'text': '测试热点洞察'}]},
                'news': '测试新闻洞察',
            }},
        )

    def test_report_card_valid(self):
        card = build_report_card()
        self.assertEqual(card['schema'], '2.0')
        self.assertEqual(card['header']['template'], 'blue')
        self.assertIn('每日热点速报', card['header']['title']['content'])
        self.assertTrue(card['body']['elements'])
        blob = json.dumps(card, ensure_ascii=False)
        # markdown 链接必须 http/https
        self.assertIn('[测试热点](https://weibo.com/x)', blob)
        self.assertIn('💥爆', blob)  # hot_level=5 → 爆标
        self.assertIn('全平台热度 Top10', blob)
        self.assertIn('[微博]', blob)  # 跨平台 Top10 注明平台
        self.assertIn('测试热点洞察', blob)
        self.assertNotIn('测试新闻洞察', blob)  # 热点卡不含新闻分析（不重复）

    def test_digest_card_valid(self):
        NewsItem.objects.create(
            title='要闻A', content='', source_url='https://cctv.com/1',
            source_name='央视新闻', ai_importance=9, is_digest=True,
            published_at=timezone.now(),
        )
        card = build_news_digest_card()
        self.assertEqual(card['schema'], '2.0')
        self.assertEqual(card['header']['template'], 'green')
        self.assertIn('每日要闻', card['header']['title']['content'])
        blob = json.dumps(card, ensure_ascii=False)
        self.assertIn('[要闻A](https://cctv.com/1)', blob)
        self.assertIn('AI 分析', blob)  # 新闻卡带新闻 AI 分析
        self.assertIn('测试新闻洞察', blob)
        self.assertNotIn('测试热点洞察', blob)  # 新闻卡不含热点分析（不重复）
        self.assertIn('**🏛 央视新闻**', blob)  # 按来源分组

    def test_digest_card_empty(self):
        blob = json.dumps(build_news_digest_card(), ensure_ascii=False)
        self.assertIn('今日暂无要闻', blob)


class DirectApiSendTest(TestCase):
    """直连 OpenAPI 发送层：消息类型 / receive_id_type 正确。"""

    @override_settings(FEISHU_USER_ID='ou_123')
    @patch('myapp.services.feishu._post_message',
           return_value=(True, PUSH_SUCCESS_PREFIX, 'om_direct'))
    def test_send_card_posts_openid_interactive(self, mock_post):
        from myapp.services.feishu import _send_card
        ok, msg, mid = _send_card({'schema': '2.0'}, recipient='ou_123')
        self.assertTrue(ok)
        mock_post.assert_called_once_with('ou_123', 'open_id', 'interactive', {'schema': '2.0'})

    @override_settings(FEISHU_USER_ID='ou_123')
    @patch('myapp.services.feishu._post_message',
           return_value=(True, PUSH_SUCCESS_PREFIX, 'om_md'))
    def test_send_markdown_posts_post_format(self, mock_post):
        from myapp.services.feishu import _send_markdown
        ok, msg, mid = _send_markdown('# 标题', recipient='ou_123')
        self.assertTrue(ok)
        called = mock_post.call_args[0]
        self.assertEqual(called[:3], ('ou_123', 'open_id', 'post'))
        self.assertIn('md', json.dumps(called[3], ensure_ascii=False))

    @override_settings(FEISHU_APP_ID='', FEISHU_APP_SECRET='', FEISHU_USER_ID='ou_123')
    @patch('myapp.services.feishu._get_tenant_token', side_effect=RuntimeError('未配置'))
    def test_tenant_token_failure_records_failed(self, *_):
        from myapp.services.feishu import do_push
        result = do_push('report', channel='card')
        self.assertFalse(result['ok'])
        self.assertIn('飞书推送失败', result['message'])
        rec = PushRecord.objects.first()
        self.assertEqual(rec.status, 'failed')


@override_settings(FEISHU_USER_ID='ou_123', FEISHU_CHAT_ID='')
class DoPushTest(TestCase):
    @patch('myapp.services.feishu._post_message',
           return_value=(False, '飞书推送失败: 网络错误', None))
    def test_send_failure_records_failed(self, *_):
        result = do_push('report', channel='card')
        self.assertFalse(result['ok'])
        self.assertIn('飞书推送失败', result['message'])
        self.assertEqual(PushRecord.objects.count(), 1)
        rec = PushRecord.objects.first()
        self.assertEqual(rec.status, 'failed')
        self.assertEqual(rec.report_type, 'report')
        self.assertEqual(rec.channel, 'card')
        self.assertEqual(rec.recipient_type, 'user')
        self.assertTrue(rec.content_preview.startswith('{"schema":"2.0"'))

    @override_settings(FEISHU_USER_ID='')
    def test_no_user_returns_config_status(self):
        result = do_push('report', channel='card')
        self.assertFalse(result['ok'])
        self.assertIn('未配置 FEISHU_USER_ID', result['message'])

    @override_settings(FEISHU_USER_ID='')
    def test_no_chat_returns_config_status(self):
        result = do_push('report', recipient_type='chat', channel='card')
        self.assertFalse(result['ok'])
        self.assertIn('未配置 FEISHU_CHAT_ID', result['message'])

    @patch('myapp.services.feishu._send_card', return_value=(True, PUSH_SUCCESS_PREFIX, 'om_test123'))
    def test_chat_recipient_success(self, *_):
        result = do_push('digest', recipient='oc_group', recipient_type='chat', channel='card')
        self.assertTrue(result['ok'])
        self.assertEqual(result['message_id'], 'om_test123')
        rec = PushRecord.objects.first()
        self.assertEqual(rec.recipient_type, 'chat')
        self.assertEqual(rec.recipient, 'oc_group')
        self.assertEqual(rec.status, 'success')
        self.assertEqual(rec.message_id, 'om_test123')
        self.assertEqual(rec.report_type, 'digest')

    @override_settings(FEISHU_USER_ID='ou_123')
    def test_markdown_channel(self):
        with patch('myapp.services.feishu._send_markdown', return_value=(True, PUSH_SUCCESS_PREFIX, 'om_md')):
            result = do_push('report', channel='markdown')
        self.assertTrue(result['ok'])
        self.assertEqual(result['channel'], 'markdown')
        rec = PushRecord.objects.first()
        self.assertEqual(rec.channel, 'markdown')
        self.assertEqual(rec.status, 'success')

    @override_settings(FEISHU_USER_ID='ou_123')
    def test_legacy_push_news_digest_returns_str(self):
        # push_news_digest() 保持返回字符串（向后兼容）
        from myapp.services.feishu import push_news_digest
        with patch('myapp.services.feishu._post_message',
                   return_value=(True, PUSH_SUCCESS_PREFIX, 'om_x')):
            msg = push_news_digest()
        self.assertIsInstance(msg, str)
        self.assertIn(PUSH_SUCCESS_PREFIX, msg)


class FeishuApiTest(TestCase):
    def setUp(self):
        self.push_url = '/api/feishu/push/'
        self.history_url = '/api/feishu/history/'
        self.preview_url = '/api/feishu/preview/'

    @override_settings(FEISHU_USER_ID='ou_test')
    @patch('myapp.services.feishu._send_card', return_value=(True, PUSH_SUCCESS_PREFIX, 'om_x'))
    def test_push_endpoint_success(self, *_):
        resp = self.client.post(
            self.push_url,
            {'report_type': 'report', 'format': 'card'},
            content_type='application/json',
        )
        self.assertEqual(resp.status_code, 200)
        data = resp.json()
        self.assertTrue(data['success'])
        self.assertEqual(data['record']['status'], 'success')
        self.assertEqual(data['record']['message_id'], 'om_x')

    def test_push_endpoint_bad_report_type(self):
        resp = self.client.post(
            self.push_url,
            {'report_type': 'bogus'},
            content_type='application/json',
        )
        self.assertEqual(resp.status_code, 400)

    def test_push_endpoint_bad_format(self):
        resp = self.client.post(
            self.push_url,
            {'format': 'bogus'},
            content_type='application/json',
        )
        self.assertEqual(resp.status_code, 400)

    def test_history_endpoint_paginated(self):
        PushRecord.objects.create(
            report_type='report', channel='card', recipient_type='user',
            recipient='ou_x', status='success', created_at=timezone.now(),
        )
        resp = self.client.get(self.history_url)
        self.assertEqual(resp.status_code, 200)
        data = resp.json()
        self.assertIn('results', data)
        self.assertEqual(len(data['results']), 1)
        self.assertEqual(data['results'][0]['status'], 'success')

    def test_preview_endpoint(self):
        resp = self.client.get(self.preview_url, {'type': 'report', 'fmt': 'card'})
        self.assertEqual(resp.status_code, 200)
        data = resp.json()
        self.assertTrue(data['success'])
        self.assertEqual(data['content']['schema'], '2.0')
