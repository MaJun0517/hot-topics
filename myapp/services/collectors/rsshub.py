"""RSSHub 后端 — 自托管 RSS 生成器（扩新闻源）。

RSSHub（github.com/DIYgod/RSSHub）把无原生 RSS 的网站/平台包装成标准 RSS feed。
本后端读 `params.routes`（如 ['/36kr/news/latest']）拼 `RSSHUB_BASE_URL + route`
后逐条 feedparser 解析（复用 agent_reach.parse_feed_urls）。base 未配置时返回 []
（走链上下一个后端，如 agent_reach 直连原始 feed）。
"""
from __future__ import annotations

from django.conf import settings

from myapp.services.collectors.agent_reach import parse_feed_urls
from myapp.services.collectors.base import BaseBackend, CollectedItem


class RssHubBackend(BaseBackend):
    name = 'rsshub'

    def fetch(self, source, timeout: int = 30) -> list[CollectedItem]:
        base = settings.RSSHUB_BASE_URL
        if not base:
            return []
        params = source.params or {}
        routes = params.get('routes') or []
        if isinstance(routes, str):
            routes = [routes]
        token = settings.RSSHUB_TOKEN

        urls: list[str] = []
        for r in routes:
            if not r:
                continue
            u = base.rstrip('/') + (r if r.startswith('/') else '/' + r)
            if token:
                u += ('&' if '?' in u else '?') + f'key={token}'
            urls.append(u)
        if not urls:
            return []
        return parse_feed_urls(urls, timeout=timeout)
