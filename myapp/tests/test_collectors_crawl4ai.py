"""Crawl4AI 后端测试（mock HTTP）"""
from unittest.mock import patch
from django.test import TestCase, override_settings
from myapp.models import Platform, Source
from myapp.services.collectors.crawl4ai import Crawl4AIBackend

MD = """# 微博热搜
1. 渲染后话题  888888
"""

# crawl4ai 0.9.x 的 markdown 字段是嵌套 dict
RESP = {'results': [{'markdown': {'raw_markdown': MD}}]}


@override_settings(CRAWL4AI_URL='http://localhost:11235', CRAWL4AI_TOKEN='local-token')
class Crawl4AIBackendTest(TestCase):
    def setUp(self):
        self.p = Platform.objects.create(name='微博', slug='weibo', color='#111', icon='1')

    def test_render_then_parse(self):
        source = Source.objects.create(
            name='微博热搜', slug='weibo-hot', source_type=Source.SourceType.HOTLIST_PAGE,
            platform=self.p, params={'url': 'https://s.weibo.com/top/summary'},
            backend_chain=['crawl4ai'],
        )
        fake_resp = type('R', (), {'status_code': 200, 'json': lambda self: RESP})
        with patch('myapp.services.collectors.crawl4ai.httpx.post',
                   return_value=fake_resp()) as m:
            items = Crawl4AIBackend().fetch(source)
        self.assertEqual(len(items), 1)
        self.assertEqual(items[0].title, '渲染后话题')
        self.assertEqual(items[0].heat_score, 888888)
        m.assert_called_once()

    def test_request_carries_urls_array_and_token(self):
        source = Source.objects.create(
            name='微博热搜', slug='weibo-hot', source_type=Source.SourceType.HOTLIST_PAGE,
            platform=self.p, params={'url': 'https://s.weibo.com/top/summary'},
            backend_chain=['crawl4ai'],
        )
        fake_resp = type('R', (), {'status_code': 200, 'json': lambda self: RESP})
        with patch('myapp.services.collectors.crawl4ai.httpx.post',
                   return_value=fake_resp()) as m:
            Crawl4AIBackend().fetch(source)
        kwargs = m.call_args.kwargs
        self.assertEqual(kwargs['headers']['Authorization'], 'Bearer local-token')
        self.assertEqual(kwargs['json']['urls'], ['https://s.weibo.com/top/summary'])

    def test_no_url_returns_empty(self):
        source = Source.objects.create(
            name='空', slug='empty', source_type=Source.SourceType.HOTLIST_PAGE,
            platform=self.p, params={}, backend_chain=['crawl4ai'],
        )
        self.assertEqual(Crawl4AIBackend().fetch(source), [])


@override_settings(CRAWL4AI_URL='')
class Crawl4AIBackendFallbackTest(TestCase):
    def test_direct_html_when_no_server(self):
        self.p = Platform.objects.create(name='微博', slug='weibo', color='#111', icon='1')
        source = Source.objects.create(
            name='微博热搜', slug='weibo-hot', source_type=Source.SourceType.HOTLIST_PAGE,
            platform=self.p, params={'url': 'https://s.weibo.com/top/summary'},
            backend_chain=['crawl4ai'],
        )
        html = '<html><body>1. 直连话题  666666</body></html>'
        fake_resp = type('R', (), {'text': html, 'raise_for_status': lambda self: None})
        with patch('myapp.services.collectors.crawl4ai.httpx.get',
                   return_value=fake_resp()):
            items = Crawl4AIBackend().fetch(source)
        self.assertEqual(len(items), 1)
        self.assertEqual(items[0].title, '直连话题')
