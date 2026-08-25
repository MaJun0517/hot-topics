"""Firecrawl 后端 — 云抓取兜底（自托管失败时的第三级）。"""
from __future__ import annotations

import httpx
from django.conf import settings

from myapp.services.collectors.base import BaseBackend, CollectedItem
from myapp.services.collectors.hotlist_parsers import get_hotlist_parser


class FirecrawlBackend(BaseBackend):
    name = 'firecrawl'

    def fetch(self, source, timeout: int = 30) -> list[CollectedItem]:
        url = (source.params or {}).get('url', '')
        if not url or not settings.FIRECRAWL_API_KEY:
            return []
        # SPA 页（如抖音热榜）数据为客户端 XHR 加载，需要 waitFor 等待渲染
        wait_for = (source.params or {}).get('wait_for', 0) or (source.params or {}).get('waitFor', 0)
        body = {'url': url, 'formats': ['markdown']}
        if wait_for:
            body['waitFor'] = int(wait_for)
        try:
            r = httpx.post(
                f'{settings.FIRECRAWL_API_URL.rstrip("/")}/v1/scrape',
                headers={'Authorization': f'Bearer {settings.FIRECRAWL_API_KEY}'},
                json=body,
                timeout=max(timeout, 60),
            )
            if r.status_code != 200:
                return []
            markdown = (r.json().get('data') or {}).get('markdown', '')
        except httpx.HTTPError:
            return []
        if not markdown:
            return []
        parser = get_hotlist_parser(source.slug)
        if parser is None:
            return []
        return parser(markdown)
