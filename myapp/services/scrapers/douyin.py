"""抖音热榜抓取器 — 官方 JSON API"""
from __future__ import annotations

from myapp.services.scrapers.base import SESSION, ScrapedItem

API_URL = 'https://www.iesdouyin.com/web/api/v2/hotsearch/billboard/word/'
# label: 0=普通, 3=热, 5=爆（其余按普通处理）
_HOT_LEVELS = {0, 3, 5}


def fetch() -> list[ScrapedItem]:
    r = SESSION.get(API_URL, headers={'Referer': 'https://www.douyin.com/'})
    data = r.json()
    results = []
    for i, w in enumerate((data.get('word_list') or [])[:10]):
        word = w.get('word', '')
        label = w.get('label', 0)
        position = w.get('position') or (i + 1)
        results.append(ScrapedItem(
            title=word,
            url=w.get('share_url') or f'https://www.douyin.com/search/{word}',
            heat_score=int(w.get('hot_value', 0)),
            summary=f'抖音热榜第{position}位',
            hot_level=label if label in _HOT_LEVELS else 0,
        ))
    return results
