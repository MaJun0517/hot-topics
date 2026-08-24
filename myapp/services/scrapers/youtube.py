"""YouTube Trending 抓取器 — AnySearch 兜底（国内网络受限）"""
from __future__ import annotations

from myapp.services.scrapers.base import ScrapedItem, anysearch_fallback


def fetch() -> list[ScrapedItem]:
    return anysearch_fallback(
        query='YouTube trending today',
        domain='general',
        sub_domain='general.general',
    )
