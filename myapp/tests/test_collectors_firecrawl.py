"""Firecrawl 后端测试（mock HTTP）"""
from unittest.mock import patch
from django.test import TestCase, override_settings
from myapp.models import Platform, Source
from myapp.services.collectors.firecrawl import FirecrawlBackend

MD = """# 知乎热榜
1. 云端话题  456789
"""


@override_settings(FIRECRAWL_API_KEY='sk-test')
class FirecrawlBackendTest(TestCase):
    def setUp(self):
        self.p = Platform.objects.create(name='知乎', slug='zhihu', color='#111', icon='1')

    def test_scrape_then_parse(self):
        source = Source.objects.create(
            name='知乎热榜', slug='zhihu-hot', source_type=Source.SourceType.HOTLIST_PAGE,
            platform=self.p, params={'url': 'https://www.zhihu.com/hot'},
            backend_chain=['firecrawl'],
        )
        fake_resp = type('R', (), {'status_code': 200, 'json': lambda self: {'data': {'markdown': MD}}})
        with patch('myapp.services.collectors.firecrawl.httpx.post',
                   return_value=fake_resp()) as m:
            items = FirecrawlBackend().fetch(source)
        self.assertEqual(len(items), 1)
        self.assertEqual(items[0].title, '云端话题')
        m.assert_called_once()
        # 请求带 Authorization
        call_kwargs = m.call_args.kwargs
        self.assertEqual(call_kwargs['headers']['Authorization'], 'Bearer sk-test')

    def test_no_key_returns_empty(self):
        source = Source.objects.create(
            name='知乎热榜', slug='zhihu-hot', source_type=Source.SourceType.HOTLIST_PAGE,
            platform=self.p, params={'url': 'https://www.zhihu.com/hot'},
            backend_chain=['firecrawl'],
        )
        with override_settings(FIRECRAWL_API_KEY=''):
            self.assertEqual(FirecrawlBackend().fetch(source), [])
