"""Playwright 后端 — 浏览器自动化采集（SPA/XHR 热榜 + 登录会话）。

适用其它后端做不到的场景：
  - intercept 模式：截获页面 XHR 的 JSON 响应（页面自带请求签名，天然绕过反爬），
    如抖音热榜接口（替代 firecrawl 傻等 8000ms）。
  - render 模式：wait_for_selector 后解析真实渲染后的页面文本。
  - storage_state 会话：登录一次持久化 cookies 绕登录墙（如知乎），可选激活。

依赖：`playwright` 包 + chromium 二进制；未安装时优雅降级返回 []（同 yt-dlp best-effort）。
登录会话：`manage.py login_session <slug>` 有头登录一次 → sessions/<slug>.json。
"""
from __future__ import annotations

import logging
import re
import time
from pathlib import Path

from django.conf import settings

from myapp.services.collectors.base import BaseBackend, CollectedItem
from myapp.services.collectors.hotlist_parsers import get_hotlist_parser
from myapp.services.collectors.public_api import _get_path, parse_item_list

logger = logging.getLogger(__name__)

_LOGIN_WALL_MSG = '需重新登录：运行 manage.py login_session <source_slug>'


class LoginWallError(Exception):
    """检测到登录墙/登录态失效。run_source 会把它记为 last_error 并降级下一后端。"""


def _playwright_available() -> bool:
    """playwright 包未安装 → False（采集优雅降级，不阻塞其它源）。

    chromium 二进制不在这里预探测：探测需额外 spawn 驱动，且会在命令退出时产生
    `Task was destroyed` 噪音。二进制缺失由 `fetch()` 的 `launch()` 失败捕获——
    打 warning + 重抛，run_source 照常降级到链上下一个后端（有日志可见）。
    """
    try:
        import playwright  # noqa: F401
        return True
    except ImportError:
        logger.warning('未安装 playwright：pip install playwright && playwright install chromium')
        return False


def _session_path(source) -> Path:
    return Path(settings.PLAYWRIGHT_SESSION_DIR) / f'{source.slug}.json'


# 真实 Chrome UA：Playwright 默认 UA 带 HeadlessChrome 标记，反爬（如抖音）会识别并回挑战页
_UA = ('Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 '
       '(KHTML, like Gecko) Chrome/125.0.0.0 Safari/537.36')


class PlaywrightBackend(BaseBackend):
    name = 'playwright'

    def fetch(self, source, timeout: int = 30) -> list[CollectedItem]:
        if not _playwright_available():
            return []
        params = source.params or {}
        sp = _session_path(source)
        use_session = bool(params.get('storage_state'))
        if use_session and not sp.is_file():
            return []  # 会话缺失 → 静默走链上下一个后端（可选链）

        from playwright.sync_api import sync_playwright

        mode = params.get('mode', 'render')
        with sync_playwright() as p:
            try:
                browser = p.chromium.launch(headless=settings.PLAYWRIGHT_HEADLESS)
            except Exception as e:  # noqa: BLE001 — 驱动/二进制缺失/版本漂移
                logger.warning('playwright chromium 启动失败（%s）；SPA/XHR 源将降级到链上下一个后端', e)
                raise
            try:
                ctx = browser.new_context(
                    storage_state=str(sp) if use_session else None,
                    user_agent=_UA,
                )
                page = ctx.new_page()
                if mode == 'intercept':
                    return self._intercept(page, source, timeout)
                return self._render(page, source, timeout)
            finally:
                browser.close()

    # ---- intercept 模式：截获 XHR JSON ----

    def _intercept(self, page, source, timeout: int) -> list[CollectedItem]:
        params = source.params or {}
        pattern = params.get('intercept_url_pattern') or ''
        captured: dict = {}

        def _on_response(resp):
            # 只捕获首个匹配的 JSON（避免后到的空/挑战响应覆盖好数据）
            if re.search(pattern, resp.url) and 'body' not in captured:
                try:
                    data = resp.json()
                except Exception:  # noqa: BLE001 — 非 JSON 响应忽略
                    return
                if isinstance(data, dict):
                    captured['body'] = data

        page.on('response', _on_response)
        page.goto(params.get('url', ''), wait_until='domcontentloaded',
                  timeout=settings.PLAYWRIGHT_TIMEOUT_MS)
        # 页面加载后给 XHR 一点时间；捕获到即停。
        # 必须用 page.wait_for_timeout（会泵 Playwright 事件循环让 on('response') 触发），
        # 不能用 time.sleep —— 那会阻塞事件循环，处理器永远不执行。
        deadline = time.time() + min(int(timeout), 20)
        while not captured and time.time() < deadline:
            page.wait_for_timeout(500)

        if self._login_wall(page, params):
            raise LoginWallError(_LOGIN_WALL_MSG)
        data = captured.get('body')
        if not data:
            return []
        items_data = _get_path(data, params.get('item_key', ''))
        if not isinstance(items_data, list):
            return []
        return parse_item_list(items_data, params)

    # ---- render 模式：解析渲染后的页面文本 ----

    def _render(self, page, source, timeout: int) -> list[CollectedItem]:
        params = source.params or {}
        page.goto(params.get('url', ''), wait_until='domcontentloaded',
                  timeout=settings.PLAYWRIGHT_TIMEOUT_MS)
        sel = params.get('wait_for_selector')
        if sel:
            page.wait_for_selector(sel, timeout=settings.PLAYWRIGHT_TIMEOUT_MS)
        else:
            page.wait_for_timeout(1500)  # 无选择器时兜底等渲染

        if self._login_wall(page, params):
            raise LoginWallError(_LOGIN_WALL_MSG)
        text = page.inner_text('body')
        parser = get_hotlist_parser(source.slug)
        if not parser:
            return []
        return parser(text) or []

    # ---- 登录墙检测 ----

    @staticmethod
    def _login_wall(page, params: dict) -> bool:
        sel = params.get('login_wall_selector')
        if not sel:
            return False
        try:
            return page.locator(sel).count() > 0
        except Exception:  # noqa: BLE001
            return False
