"""AI 调研工具测试（mock HTTP/子进程）"""
from unittest.mock import patch
from django.test import TestCase
from myapp.services.ai_agent.tool_registry import get_tool


class WebLookupTest(TestCase):
    def test_jina_fetch(self):
        fake = type('R', (), {'status_code': 200, 'text': '这是网页正文内容。' * 50})
        with patch('myapp.services.ai_agent.tools.httpx.get', return_value=fake()) as m:
            result = get_tool('web_lookup').invoke({'url': 'https://example.com/a'})
        self.assertIn('这是网页正文', result['text'])
        self.assertLessEqual(len(result['text']), 6000)
        m.assert_called_once()


class PlatformSearchTest(TestCase):
    def test_bilibili(self):
        j = {'code': 0, 'data': {'result': [{'title': '<em>测试</em>视频', 'bvid': 'BV1x', 'author': 'up主'}]}}
        fake = type('R', (), {'status_code': 200, 'json': lambda self: j})
        with patch('myapp.services.ai_agent.tools.httpx.get', return_value=fake()):
            result = get_tool('platform_search').invoke({'platform': 'bilibili', 'keyword': 'AI'})
        self.assertEqual(result['items'][0]['title'], '测试视频')

    def test_bilibili_error_surfaces(self):
        j = {'code': -403, 'message': '非法访问'}
        fake = type('R', (), {'status_code': 200, 'json': lambda self: j})
        with patch('myapp.services.ai_agent.tools.httpx.get', return_value=fake()):
            result = get_tool('platform_search').invoke({'platform': 'bilibili', 'keyword': 'AI'})
        self.assertEqual(result['items'], [])
        self.assertIn('error', result)
        self.assertIn('-403', result['error'])


class RssReadTest(TestCase):
    def test_feed(self):
        import feedparser
        fake_feed = type('F', (), {'entries': [
            {'title': '标题甲', 'link': 'https://x.com/1',
             'summary': '摘要', 'published': '2026-08-01'}]})(),
        with patch('myapp.services.ai_agent.tools.feedparser.parse', return_value=fake_feed[0]):
            result = get_tool('rss_read').invoke({'feed_url': 'https://x.com/feed'})
        self.assertEqual(result['items'][0]['title'], '标题甲')
