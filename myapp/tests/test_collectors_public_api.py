"""通用公开 JSON API 后端测试（mock HTTP）"""
from unittest.mock import patch
from django.test import TestCase
from myapp.models import Platform, Source
from myapp.services.collectors.public_api import PublicApiBackend, _get_path

WEIBO_JSON = {
    'ok': 1,
    'data': {'realtime': [
        {'word': '热点A', 'num': 1762102, 'word_scheme': '#热点A#'},
        {'word': '热点B', 'num': 998877},
    ]},
}

BILI_JSON = {
    'code': 0,
    'data': {'list': [
        {'bvid': 'BV1abc', 'title': '视频甲', 'stat': {'view': 12345, 'like': 100}},
        {'bvid': 'BV2def', 'title': '视频乙', 'stat': {'view': 54321, 'like': 999}},
    ]},
}


class GetPathTest(TestCase):
    def test_nested(self):
        self.assertEqual(_get_path({'a': {'b': [1, 2]}}, 'a.b'), [1, 2])
        self.assertEqual(_get_path({'a': 1}, 'a.b'), None)
        self.assertEqual(_get_path({'a': 1}, ''), {'a': 1})


class PublicApiBackendTest(TestCase):
    def setUp(self):
        self.p = Platform.objects.create(name='微博', slug='weibo', color='#111', icon='1')

    def test_weibo(self):
        source = Source.objects.create(
            name='微博热搜', slug='weibo-hot', source_type=Source.SourceType.HOTLIST_PAGE,
            platform=self.p,
            params={
                'url': 'https://weibo.com/ajax/side/hotSearch',
                'item_key': 'data.realtime', 'title_key': 'word', 'heat_key': 'num',
                'url_template': 'https://s.weibo.com/weibo?q={title}',
            },
            backend_chain=['public_api'],
        )
        fake_resp = type('R', (), {'json': lambda self: WEIBO_JSON, 'raise_for_status': lambda self: None})
        with patch('myapp.services.collectors.public_api.httpx.get',
                   return_value=fake_resp()):
            items = PublicApiBackend().fetch(source)
        self.assertEqual(len(items), 2)
        self.assertEqual(items[0].title, '热点A')
        self.assertEqual(items[0].heat_score, 1762102)
        self.assertIn('s.weibo.com/weibo?q=', items[0].url)

    def test_bilibili_nested_heat_and_id_url(self):
        source = Source.objects.create(
            name='B站热门', slug='bilibili-hot', source_type=Source.SourceType.AGENT_REACH,
            platform=self.p,
            params={
                'url': 'https://api.bilibili.com/x/web-interface/ranking/v2?rid=0&type=all',
                'item_key': 'data.list', 'title_key': 'title', 'heat_key': 'stat.view',
                'url_key': 'bvid', 'url_template': 'https://www.bilibili.com/video/{id}',
            },
            backend_chain=['public_api'],
        )
        fake_resp = type('R', (), {'json': lambda self: BILI_JSON, 'raise_for_status': lambda self: None})
        with patch('myapp.services.collectors.public_api.httpx.get',
                   return_value=fake_resp()):
            items = PublicApiBackend().fetch(source)
        self.assertEqual(items[0].title, '视频甲')
        self.assertEqual(items[0].heat_score, 12345)
        self.assertEqual(items[0].url, 'https://www.bilibili.com/video/BV1abc')

    def test_error_returns_empty(self):
        source = Source.objects.create(
            name='坏', slug='bad', source_type=Source.SourceType.HOTLIST_PAGE,
            platform=self.p, params={'url': 'https://x.com/api'},
            backend_chain=['public_api'],
        )
        with patch('myapp.services.collectors.public_api.httpx.get',
                   side_effect=Exception('down')):
            self.assertEqual(PublicApiBackend().fetch(source), [])
