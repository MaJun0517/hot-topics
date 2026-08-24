"""
数据采集器注册表 — 平台 slug → 抓取函数。

新增平台只需：写一个 fetch() -> list[ScrapedItem] 的模块并注册到此表，
上层（ingest / 管理命令 / API）无需改动。
"""
from __future__ import annotations

from typing import Callable

from myapp.services.scrapers import cctv, douyin, toutiao, weibo, xiaohongshu, youtube
from myapp.services.scrapers.base import ScrapedItem

# slug → fetch 函数（fetches 返回 list[ScrapedItem]）
SCRAPER_REGISTRY: dict[str, Callable[[], list[ScrapedItem]]] = {
    'douyin': douyin.fetch,
    'weibo': weibo.fetch,
    'toutiao': toutiao.fetch,
    'xiaohongshu': xiaohongshu.fetch,
    'cctv': cctv.fetch,
    'youtube': youtube.fetch,
}


def get_scraper(slug: str) -> Callable[[], list[ScrapedItem]] | None:
    """按 slug 获取抓取函数，未注册返回 None"""
    return SCRAPER_REGISTRY.get(slug)


def fetch_platform(slug: str) -> list[ScrapedItem]:
    """抓取单个平台数据；未注册或失败时返回空列表"""
    scraper = get_scraper(slug)
    if scraper is None:
        return []
    try:
        return scraper()
    except Exception:
        return []


__all__ = [
    'SCRAPER_REGISTRY',
    'get_scraper',
    'fetch_platform',
    'ScrapedItem',
]
