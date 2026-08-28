"""AI 调研工具测试（mock HTTP/子进程）+ SSRF URL 校验"""
from unittest.mock import patch

from django.test import TestCase

from myapp.services.ai_agent.tool_registry import get_tool
from myapp.services.ai_agent.tools import _validate_url

# 公网 IP 的假 DNS 解析结果（example.com / x.com 等公网域名模拟）
_PUBLIC_DNS = [(2, 1, 6, '', ('93.184.216.34', 0))]


class WebLookupTest(TestCase):
    def test_jina_fetch(self):
        fake = type('R', (), {'status_code': 200, 'text': '这是网页正文内容。' * 50})
        with patch('myapp.services.ai_agent.tools.httpx.get', return_value=fake()) as m, \
             patch('myapp.services.ai_agent.tools.socket.getaddrinfo', return_value=_PUBLIC_DNS):
            result = get_tool('web_lookup').invoke({'url': 'https://example.com/a'})
        self.assertIn('这是网页正文', result['text'])
        self.assertLessEqual(len(result['text']), 6000)
        m.assert_called_once()

    def test_rejects_internal_url_before_fetch(self):
        # SSRF：内网地址直接拦截，不发 HTTP 请求
        with patch('myapp.services.ai_agent.tools.httpx.get') as m:
            result = get_tool('web_lookup').invoke({'url': 'http://127.0.0.1:8000/admin/'})
        m.assert_not_called()
        self.assertIn('error', result)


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
        with patch('myapp.services.ai_agent.tools.feedparser.parse', return_value=fake_feed[0]) as m, \
             patch('myapp.services.ai_agent.tools.socket.getaddrinfo', return_value=_PUBLIC_DNS):
            result = get_tool('rss_read').invoke({'feed_url': 'https://x.com/feed'})
        self.assertEqual(result['items'][0]['title'], '标题甲')
        m.assert_called_once_with('https://x.com/feed')

    def test_rejects_internal_feed_url(self):
        # SSRF：rss_read 直连服务器抓取，内网地址必须拦截（关键通道）
        with patch('myapp.services.ai_agent.tools.feedparser.parse') as m:
            result = get_tool('rss_read').invoke({'feed_url': 'http://169.254.169.254/latest/meta-data/'})
        m.assert_not_called()
        self.assertIn('error', result)


class UrlValidationTest(TestCase):
    """_validate_url 单元测试（SSRF 防护核心）。"""

    def test_accepts_public_https(self):
        with patch('myapp.services.ai_agent.tools.socket.getaddrinfo', return_value=_PUBLIC_DNS):
            self.assertIsNone(_validate_url('https://example.com/page'))

    def test_rejects_non_http_scheme(self):
        self.assertIsNotNone(_validate_url('file:///etc/passwd'))
        self.assertIsNotNone(_validate_url('ftp://example.com/x'))

    def test_rejects_loopback_ip(self):
        self.assertIsNotNone(_validate_url('http://127.0.0.1:5432/feed'))

    def test_rejects_localhost_hostname(self):
        self.assertIsNotNone(_validate_url('http://localhost:8000/admin/'))
        self.assertIsNotNone(_validate_url('http://myapp.localhost/'))

    def test_rejects_private_ip(self):
        self.assertIsNotNone(_validate_url('http://192.168.1.1/feed'))
        self.assertIsNotNone(_validate_url('http://10.0.0.5/feed'))
        self.assertIsNotNone(_validate_url('http://172.16.0.9/feed'))

    def test_rejects_cloud_metadata(self):
        self.assertIsNotNone(_validate_url('http://169.254.169.254/latest/meta-data/'))
        self.assertIsNotNone(_validate_url('http://metadata.google.internal/'))

    def test_rejects_internal_tld(self):
        self.assertIsNotNone(_validate_url('http://db.internal/'))
        self.assertIsNotNone(_validate_url('http://router.local/'))

    def test_rejects_dns_rebinding(self):
        # 域名解析到内网 IP（localtest.me 风格）→ 必须拦截
        with patch('myapp.services.ai_agent.tools.socket.getaddrinfo',
                   return_value=[(2, 1, 6, '', ('127.0.0.1', 0))]):
            self.assertIsNotNone(_validate_url('http://localtest.me/feed'))

    def test_rejects_unresolvable_host(self):
        with patch('myapp.services.ai_agent.tools.socket.getaddrinfo',
                   side_effect=__import__('socket').gaierror):
            self.assertIsNotNone(_validate_url('http://no-such-host-zzz.example/'))
