"""Playwright 后端测试（mock sync_playwright，不依赖真实浏览器/二进制）。"""
from unittest.mock import MagicMock, patch

from django.test import TestCase, override_settings
from myapp.models import Platform, Source
from myapp.services.collectors.playwright import LoginWallError, PlaywrightBackend


def _make_source(platform_slug, params):
    p = Platform.objects.create(name=platform_slug, slug=platform_slug, color='#111', icon='1')
    return Source.objects.create(
        name=platform_slug, slug=f'{platform_slug}-hot',
        source_type=Source.SourceType.HOTLIST_PAGE,
        platform=p, params=params, backend_chain=['playwright'],
    )


def _fake_playwright(page):
    """构造 mock 的 sync_playwright 上下文链。"""
    ctx = MagicMock()
    ctx.new_page.return_value = page
    browser = MagicMock()
    browser.new_context.return_value = ctx
    pw = MagicMock()
    pw.chromium.launch.return_value = browser
    return pw


class PlaywrightBackendTest(TestCase):
    def test_playwright_unavailable_returns_empty(self):
        src = _make_source('douyin', {'url': 'https://www.douyin.com/hot', 'mode': 'intercept'})
        with patch('myapp.services.collectors.playwright._playwright_available',
                   return_value=False):
            self.assertEqual(PlaywrightBackend().fetch(src), [])

    @override_settings(PLAYWRIGHT_SESSION_DIR='/nonexistent/sessions')
    def test_session_missing_returns_empty(self):
        # storage_state 配置了但会话文件不存在 → 静默走链上下一个后端
        src = _make_source('zhihu', {'url': 'https://www.zhihu.com/hot', 'mode': 'render',
                                     'storage_state': 'zhihu-hot'})
        with patch('myapp.services.collectors.playwright._playwright_available',
                   return_value=True):
            self.assertEqual(PlaywrightBackend().fetch(src), [])

    @override_settings(PLAYWRIGHT_HEADLESS=True)
    def test_intercept_mode_parses_json(self):
        src = _make_source('douyin', {
            'url': 'https://www.douyin.com/hot', 'mode': 'intercept',
            'intercept_url_pattern': r'hot/search/list',
            'item_key': 'data.hot_board_list', 'title_key': 'word',
            'heat_key': 'hot_value',
            'url_template': 'https://www.douyin.com/search/{title}',
        })
        page = MagicMock()
        fake_resp = MagicMock()
        fake_resp.url = 'https://www.douyin.com/aweme/v1/web/hot/search/list/'
        fake_resp.json.return_value = {'data': {'hot_board_list': [
            {'word': '测试词条', 'hot_value': 12345},
        ]}}
        # on('response', handler) 立即用 fake 响应触发 handler，模拟截获
        page.on.side_effect = lambda evt, h: h(fake_resp) if evt == 'response' else None

        with patch('myapp.services.collectors.playwright._playwright_available',
                   return_value=True), \
             patch('playwright.sync_api.sync_playwright') as sp:
            sp.return_value.__enter__.return_value = _fake_playwright(page)
            items = PlaywrightBackend().fetch(src)
        self.assertEqual(len(items), 1)
        self.assertEqual(items[0].title, '测试词条')
        self.assertEqual(items[0].heat_score, 12345)
        self.assertEqual(items[0].url, 'https://www.douyin.com/search/%E6%B5%8B%E8%AF%95%E8%AF%8D%E6%9D%A1')

    @override_settings(PLAYWRIGHT_HEADLESS=True)
    def test_render_mode_uses_parser(self):
        src = _make_source('baidu', {'url': 'https://top.baidu.com', 'mode': 'render',
                                     'wait_for_selector': '.board'})
        page = MagicMock()
        page.inner_text.return_value = '1. 测试标题  12345'
        fake = lambda text: [MagicMock(title='解析', url='https://x.com', heat_score=5)]
        with patch('myapp.services.collectors.playwright._playwright_available',
                   return_value=True), \
             patch('playwright.sync_api.sync_playwright') as sp, \
             patch('myapp.services.collectors.playwright.get_hotlist_parser',
                   return_value=fake):
            sp.return_value.__enter__.return_value = _fake_playwright(page)
            items = PlaywrightBackend().fetch(src)
        page.wait_for_selector.assert_called_once()
        self.assertEqual(len(items), 1)
        self.assertEqual(items[0].title, '解析')

    @override_settings(PLAYWRIGHT_HEADLESS=True)
    def test_login_wall_raises(self):
        src = _make_source('zhihu', {'url': 'https://www.zhihu.com/hot', 'mode': 'render',
                                     'login_wall_selector': '.SignFlow'})
        page = MagicMock()
        page.locator.return_value.count.return_value = 1  # 登录墙存在
        with patch('myapp.services.collectors.playwright._playwright_available',
                   return_value=True), \
             patch('playwright.sync_api.sync_playwright') as sp:
            sp.return_value.__enter__.return_value = _fake_playwright(page)
            with self.assertRaises(LoginWallError):
                PlaywrightBackend().fetch(src)
