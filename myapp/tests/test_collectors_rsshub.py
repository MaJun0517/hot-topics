"""RSSHub 后端测试（mock 网络/feedparser，不依赖真实容器）。"""
from unittest.mock import MagicMock, patch

from django.test import TestCase, override_settings
from myapp.models import Platform, Source
from myapp.services.collectors.rsshub import RssHubBackend


def _make_source(platform_slug, params):
    p = Platform.objects.create(name=platform_slug, slug=platform_slug, color='#111',
                                icon='1', category='news')
    return Source.objects.create(
        name=platform_slug, slug=f'{platform_slug}-news', source_type=Source.SourceType.RSS,
        platform=p, params=params, backend_chain=['rsshub'],
    )


class RssHubBackendTest(TestCase):
    @override_settings(RSSHUB_BASE_URL='')
    def test_no_base_url_returns_empty(self):
        src = _make_source('rss', {'routes': ['/36kr/news/latest']})
        self.assertEqual(RssHubBackend().fetch(src), [])

    @override_settings(RSSHUB_BASE_URL='http://localhost:1200', RSSHUB_TOKEN='tok123')
    def test_url_composition_with_token(self):
        src = _make_source('rss', {'routes': ['/36kr/news/latest', '/sspai/matrix']})
        with patch('myapp.services.collectors.rsshub.parse_feed_urls',
                   return_value=[]) as m:
            RssHubBackend().fetch(src)
        urls = m.call_args.args[0]
        self.assertEqual(urls, [
            'http://localhost:1200/36kr/news/latest?key=tok123',
            'http://localhost:1200/sspai/matrix?key=tok123',
        ])

    @override_settings(RSSHUB_BASE_URL='http://localhost:1200', RSSHUB_TOKEN='')
    def test_no_token_no_query(self):
        src = _make_source('rss', {'routes': ['/36kr/news/latest']})
        with patch('myapp.services.collectors.rsshub.parse_feed_urls',
                   return_value=[]) as m:
            RssHubBackend().fetch(src)
        self.assertEqual(m.call_args.args[0],
                         ['http://localhost:1200/36kr/news/latest'])

    @override_settings(RSSHUB_BASE_URL='http://localhost:1200')
    def test_passes_through_parsed_items(self):
        src = _make_source('rss', {'routes': ['/36kr/news/latest']})
        with patch('myapp.services.collectors.rsshub.parse_feed_urls',
                   return_value=[{'title': 'A', 'url': 'https://x.com/a'}]):
            out = RssHubBackend().fetch(src)
        self.assertEqual(len(out), 1)
        self.assertEqual(out[0]['title'], 'A')

    @override_settings(RSSHUB_BASE_URL='http://localhost:1200')
    def test_empty_routes_returns_empty(self):
        src = _make_source('rss', {'routes': []})
        self.assertEqual(RssHubBackend().fetch(src), [])


class RssHubChainFallbackTest(TestCase):
    """rsshub 返回空时，run_source 应回落链上下一个后端（agent_reach 直连原始 feed）。"""

    @override_settings(RSSHUB_BASE_URL='')
    def test_falls_through_to_next_backend(self):
        p = Platform.objects.create(name='rss', slug='rss', color='#111', icon='1', category='news')
        src = Source.objects.create(
            name='36氪', slug='rss-36kr', source_type=Source.SourceType.RSS, platform=p,
            params={'routes': ['/36kr/news/latest'], 'urls': ['https://36kr.com/feed']},
            backend_chain=['rsshub', 'agent_reach'],
        )
        fake_http = MagicMock(); fake_http.content = b'<rss/>'
        parsed = MagicMock(); parsed.entries = [{'title': '直连标题', 'link': 'https://x.com/1'}]
        with patch('myapp.services.collectors.agent_reach.httpx.get',
                   return_value=fake_http), \
             patch('myapp.services.collectors.agent_reach.feedparser.parse',
                   return_value=parsed):
            from myapp.services.collectors import run_source
            items, err = run_source(src)
        self.assertEqual(err, None)
        self.assertEqual(len(items), 1)
        self.assertEqual(items[0].title, '直连标题')
