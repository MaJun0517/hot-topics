"""Agent-Reach 后端测试（重写后：RSS feedparser + 油管 yt_dlp，mock 网络/库）。"""
import time
from unittest.mock import MagicMock, patch

from django.test import TestCase
from myapp.models import Platform, Source
from myapp.services.collectors.agent_reach import (
    AgentReachBackend, _rss_dt, fetch_feed, fetch_youtube,
)


def _make_source(source_type, platform_slug, params):
    p = Platform.objects.create(name=platform_slug, slug=platform_slug, color='#111', icon='1')
    return Source.objects.create(
        name=platform_slug, slug=f'{platform_slug}-hot', source_type=source_type,
        platform=p, params=params, backend_chain=['agent_reach'],
    )


class RssDtTest(TestCase):
    def test_returns_aware_utc(self):
        pt = time.struct_time((2026, 8, 25, 7, 0, 0, 2, 237, 0))
        dt = _rss_dt(pt)
        self.assertEqual(dt.year, 2026)
        self.assertEqual(dt.utcoffset().total_seconds(), 0)  # aware UTC

    def test_none_published(self):
        self.assertIsNone(_rss_dt(None))


class FetchFeedTest(TestCase):
    def test_multi_feed_aggregates(self):
        fake_http = MagicMock()
        fake_http.content = b'<rss/>'
        entry = {
            'title': '标题A', 'link': 'https://x.com/a', 'summary': '摘要',
            'published_parsed': time.struct_time((2026, 8, 25, 7, 0, 0, 2, 237, 0)),
        }
        parsed = MagicMock()
        parsed.entries = [entry, {'title': '无链接'}]
        src = _make_source(Source.SourceType.RSS, 'rss',
                           {'urls': ['https://a.com/feed', 'https://b.com/feed']})
        with patch('myapp.services.collectors.agent_reach.httpx.get',
                   return_value=fake_http) as m, \
             patch('myapp.services.collectors.agent_reach.feedparser.parse',
                   return_value=parsed):
            items = fetch_feed(src)
        self.assertEqual(m.call_count, 2)   # 两个 feed 都抓
        # 每个 feed 产出 1 条（无链接条目被跳过）→ 共 2 条
        self.assertEqual(len(items), 2)
        self.assertEqual(items[0].title, '标题A')
        self.assertEqual(items[0].url, 'https://x.com/a')
        self.assertEqual(items[0].heat_score, 0)
        self.assertIsNotNone(items[0].published_at)

    def test_single_feed_failure_isolated(self):
        ok_http = MagicMock(); ok_http.content = b'<rss/>'
        parsed = MagicMock()
        parsed.entries = [{'title': 'OK', 'link': 'https://x.com/ok'}]

        def fake_get(url, **kw):
            if 'bad' in url:
                raise Exception('boom')
            return ok_http
        src = _make_source(Source.SourceType.RSS, 'rss',
                           {'urls': ['https://bad.com/feed', 'https://good.com/feed']})
        with patch('myapp.services.collectors.agent_reach.httpx.get',
                   side_effect=fake_get), \
             patch('myapp.services.collectors.agent_reach.feedparser.parse',
                   return_value=parsed):
            items = fetch_feed(src)
        self.assertEqual(len(items), 1)     # 坏 feed 不影响好 feed
        self.assertEqual(items[0].title, 'OK')

    def test_no_urls_returns_empty(self):
        src = _make_source(Source.SourceType.RSS, 'rss', {'urls': []})
        with patch('myapp.services.collectors.agent_reach.httpx.get') as m:
            self.assertEqual(fetch_feed(src), [])
        m.assert_not_called()


class FetchYoutubeTest(TestCase):
    def test_entries_mapped(self):
        info = {'entries': [
            {'title': 'v1', 'webpage_url': 'https://youtu.be/x'},
            {'title': 'v2'},                       # 无 URL → 跳过
            {'title': '', 'webpage_url': 'https://youtu.be/y'},  # 空标题 → 跳过
        ]}
        fake = MagicMock()
        fake.__enter__.return_value.extract_info.return_value = info
        src = _make_source(Source.SourceType.AGENT_REACH, 'youtube', {'mode': 'youtube'})
        with patch('myapp.services.collectors.agent_reach.yt_dlp.YoutubeDL',
                   return_value=fake):
            items = fetch_youtube(src)
        self.assertEqual(len(items), 1)
        self.assertEqual(items[0].title, 'v1')
        self.assertEqual(items[0].url, 'https://youtu.be/x')

    def test_error_returns_empty(self):
        fake = MagicMock()
        fake.__enter__.return_value.extract_info.side_effect = Exception('net down')
        src = _make_source(Source.SourceType.AGENT_REACH, 'youtube', {'mode': 'youtube'})
        with patch('myapp.services.collectors.agent_reach.yt_dlp.YoutubeDL',
                   return_value=fake):
            self.assertEqual(fetch_youtube(src), [])


class AgentReachBackendDispatchTest(TestCase):
    def test_rss_dispatched_to_feed(self):
        parsed = MagicMock(); parsed.entries = [{'title': 'A', 'link': 'https://x.com/a'}]
        http = MagicMock(); http.content = b'<rss/>'
        src = _make_source(Source.SourceType.RSS, 'rss', {'urls': ['https://x.com/feed']})
        with patch('myapp.services.collectors.agent_reach.httpx.get',
                   return_value=http), \
             patch('myapp.services.collectors.agent_reach.feedparser.parse',
                   return_value=parsed):
            items = AgentReachBackend().fetch(src)
        self.assertEqual(len(items), 1)

    def test_youtube_mode_dispatch(self):
        info = {'entries': [{'title': 'v1', 'webpage_url': 'https://youtu.be/x'}]}
        fake = MagicMock()
        fake.__enter__.return_value.extract_info.return_value = info
        src = _make_source(Source.SourceType.AGENT_REACH, 'youtube', {'mode': 'youtube'})
        with patch('myapp.services.collectors.agent_reach.yt_dlp.YoutubeDL',
                   return_value=fake):
            items = AgentReachBackend().fetch(src)
        self.assertEqual(len(items), 1)

    def test_unknown_type_returns_empty(self):
        src = _make_source(Source.SourceType.HOTLIST_PAGE, 'x', {})
        self.assertEqual(AgentReachBackend().fetch(src), [])
