"""Crawl4AI 后端测试（mock HTTP）"""
from unittest.mock import patch
from django.test import TestCase, override_settings
from myapp.models import Platform, Source
from myapp.services.collectors.crawl4ai import Crawl4AIBackend

MD = """# 微博热搜
1. 测试话题一  1234567
"""


@override_settings(CRAWL4AI_URL='http://crawl4ai.test', CRAWL4AI_TOKEN='tok')
class Crawl4AIBackendTest(TestCase):
    def setUp(self):
        self.p = Platform.objects.create(name='微博', slug='weibo', color='#111', icon='1')

    def test_render_then_parse(self):
        source = Source.objects.create(
            name='微博热搜', slug='weibo-hot', source_type=Source.SourceType.HOTLIST_PAGE,
            platform=self.p, params={'url': 'https://weibo.com/hot'},
            backend_chain=['crawl4ai'],
        )
        fake_resp = type('R', (), {'status_code': 200,
                                   'json': lambda self: {'results': [{'markdown': MD}]}})
        with patch('myapp.services.collectors.crawl4ai.httpx.post',
                   return_value=fake_resp()) as m:
            items = Crawl4AIBackend().fetch(source)
        self.assertEqual(len(items), 1)
        self.assertEqual(items[0].title, '测试话题一')
        # 无 wait_for 时 crawler_config 不拼该字段
        self.assertNotIn('wait_for', m.call_args.kwargs['json']['crawler_config'])
        # 请求带 Bearer token
        self.assertEqual(m.call_args.kwargs['headers']['Authorization'], 'Bearer tok')

    def test_wait_for_passthrough(self):
        """SPA 页（如抖音）的 wait_for 透传到 crawler_config['wait_for']='timeout:{ms}'。"""
        source = Source.objects.create(
            name='抖音热榜', slug='douyin-hot', source_type=Source.SourceType.HOTLIST_PAGE,
            platform=self.p,
            params={'url': 'https://www.douyin.com/hot', 'wait_for': 8000},
            backend_chain=['crawl4ai'],
        )
        fake_resp = type('R', (), {'status_code': 200,
                                   'json': lambda self: {'results': [{'markdown': ''}]}})
        with patch('myapp.services.collectors.crawl4ai.httpx.post',
                   return_value=fake_resp()) as m:
            Crawl4AIBackend().fetch(source)
        cfg = m.call_args.kwargs['json']['crawler_config']
        self.assertEqual(cfg['wait_for'], 'timeout:8000')
        self.assertEqual(m.call_args.kwargs['json']['urls'], ['https://www.douyin.com/hot'])
