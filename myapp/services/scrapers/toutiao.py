"""头条热榜抓取器 — 官方 JSON API"""
from __future__ import annotations

from myapp.services.scrapers.base import SESSION, ScrapedItem

API_URL = 'https://www.toutiao.com/hot-event/hot-board/?origin=toutiao_pc'


def fetch() -> list[ScrapedItem]:
    r = SESSION.get(API_URL)
    data = r.json()
    results = []
    for item in (data.get('data') or [])[:10]:
        cluster_id = item.get('ClusterId', '')
        url = f'https://www.toutiao.com/trending/{cluster_id}/' if cluster_id else ''
        results.append(ScrapedItem(
            title=item.get('Title', ''),
            url=url or item.get('Url', ''),
            heat_score=int(item.get('HotValue', 0)),
            summary=f'头条热搜 · {item.get("Label", "")}',
        ))
    return results
