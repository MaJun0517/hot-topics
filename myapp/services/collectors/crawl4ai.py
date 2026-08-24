"""Crawl4AI 后端 — 自托管渲染抓取（JS 渲染 → Markdown）。

优先调用 `settings.CRAWL4AI_URL`（自托管 crawl4ai 服务）；未配置时退化为
直接 httpx 抓取 HTML + lxml 去标签（覆盖静态页）。
"""
from __future__ import annotations

import re

import httpx
from django.conf import settings

from myapp.services.collectors.base import BaseBackend, CollectedItem
from myapp.services.collectors.hotlist_parsers import get_hotlist_parser


def crawl4ai_render(url: str, timeout: int = 30) -> str | None:
    """返回页面 Markdown 文本；失败返回 None。

    兼容自托管 Crawl4AI 服务端 API（含 0.9.x 的 `urls` 数组 + Bearer token +
    `results[0].markdown` 响应结构，与招投标系统共用同一容器时适用）。
    """
    if settings.CRAWL4AI_URL:
        headers = {'Content-Type': 'application/json'}
        if settings.CRAWL4AI_TOKEN:
            headers['Authorization'] = f'Bearer {settings.CRAWL4AI_TOKEN}'
        payload = {
            'urls': [url],
            'browser_config': {'headless': True},
            'crawler_config': {
                'cache_mode': 'bypass',
                'wait_until': 'domcontentloaded',
                'page_timeout': timeout * 1000,
                'word_count_threshold': 1,  # 热榜标题短，需保留低字数块
            },
        }
        try:
            r = httpx.post(
                f'{settings.CRAWL4AI_URL.rstrip("/")}/crawl',
                json=payload,
                headers=headers,
                timeout=timeout + 10,
            )
            if r.status_code != 200:
                return None
            data = r.json()
            results = data.get('results') or data.get('data') or data
            if isinstance(results, dict):
                results = [results]
            if not results:
                return None
            markdown = (results[0] or {}).get('markdown') or ''
            if isinstance(markdown, dict):
                # crawl4ai 0.9.x 的 markdown 为 {'raw_markdown': '...', ...}
                markdown = markdown.get('raw_markdown') or ''
            return markdown or None
        except (httpx.HTTPError, ValueError):  # 连接失败 / 非 JSON 响应
            return None
    # 直连回退：抓 HTML → lxml 去脚本/样式 → 文本
    try:
        r = httpx.get(url, timeout=timeout, follow_redirects=True)
        r.raise_for_status()
        from lxml import html as lh
        doc = lh.fromstring(r.text)
        for tag in ('script', 'style', 'nav', 'footer', 'header'):
            for el in doc.xpath(f'//{tag}'):
                el.getparent().remove(el)
        text = doc.text_content()
        return re.sub(r'\n{3,}', '\n\n', text)
    except (httpx.HTTPError, Exception):  # noqa: BLE001
        return None


class Crawl4AIBackend(BaseBackend):
    name = 'crawl4ai'

    def fetch(self, source) -> list[CollectedItem]:
        url = (source.params or {}).get('url', '')
        if not url:
            return []
        markdown = crawl4ai_render(url)
        if not markdown:
            return []
        parser = get_hotlist_parser(source.slug)
        if parser is None:
            return []
        return parser(markdown)
