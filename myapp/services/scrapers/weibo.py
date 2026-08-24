"""微博热搜抓取器 — 官方 JSON API"""
from __future__ import annotations

from myapp.services.scrapers.base import SESSION, ScrapedItem

API_URL = 'https://weibo.com/ajax/side/hotSearch'


def fetch() -> list[ScrapedItem]:
    r = SESSION.get(
        API_URL,
        headers={'Referer': 'https://weibo.com/', 'Accept': 'application/json'},
    )
    data = r.json()
    results = []
    for i, item in enumerate((data.get('data', {}).get('realtime') or [])[:10]):
        word = item.get('word', '')
        scheme = item.get('word_scheme', '')
        # word_scheme 经常是 #话题# 格式，不是 URL，需校验
        url = scheme if scheme.startswith('http') else f'https://s.weibo.com/weibo?q={word}'
        rank = i + 1
        note = item.get('note', '') or item.get('category', '')
        results.append(ScrapedItem(
            title=word,
            url=url,
            heat_score=int(item.get('num', 0)),
            summary=note or f'微博热搜第{rank}位',
        ))
    return results
