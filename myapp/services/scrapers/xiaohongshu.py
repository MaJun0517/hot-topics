"""小红书热门抓取器 — 官网探索页 __INITIAL_STATE__"""
from __future__ import annotations

import json
import re

from myapp.services.scrapers.base import SESSION, ScrapedItem, parse_liked_count

EXPLORE_URL = 'https://www.xiaohongshu.com/explore'


def fetch() -> list[ScrapedItem]:
    r = SESSION.get(EXPLORE_URL)
    # 提取 __INITIAL_STATE__ JSON
    m = re.search(
        r'window\.__INITIAL_STATE__\s*=\s*({.*?})</script>',
        r.text, re.DOTALL,
    )
    if not m:
        return []

    raw = re.sub(r'(?<!\w)undefined(?!\w)', 'null', m.group(1))
    try:
        state = json.loads(raw)
    except json.JSONDecodeError:
        return []

    feeds = state.get('feed', {}).get('feeds', [])
    results = []
    for note in feeds[:10]:
        card = note.get('noteCard', {})
        user = card.get('user', {})
        interact = card.get('interactInfo', {})
        liked = parse_liked_count(interact.get('likedCount', 0))
        results.append(ScrapedItem(
            title=card.get('displayTitle', ''),
            url=f'https://www.xiaohongshu.com/explore/{note.get("id", "")}',
            heat_score=liked,
            summary=f'@{user.get("nickName", "")} · {liked}赞',
        ))
    return results
