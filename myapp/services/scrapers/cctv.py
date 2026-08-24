"""央视新闻抓取器 — 官网 HTML 抓取"""
from __future__ import annotations

from lxml import html

from myapp.services.scrapers.base import SESSION, ScrapedItem

HOME_URL = 'https://news.cctv.com/'
SITE_BASE = 'https://news.cctv.com'
_SKIP_PATTERNS = ['javascript:', 'mailto:', '#', 'download', 'app', '客户端']
_MAX_ITEMS = 10


def fetch() -> list[ScrapedItem]:
    r = SESSION.get(HOME_URL)
    tree = html.fromstring(r.text)

    results = []
    seen = set()

    # 从 HTML 中提取所有带 href 的 <a>，优先匹配文章链接
    for a in tree.xpath('//a[@href]'):
        title = (a.text_content() or '').strip()
        href = (a.get('href') or '').strip()
        if not title or not href or len(title) < 8:
            continue
        if title in seen:
            continue

        # 过滤非新闻链接
        if any(p in href.lower() for p in _SKIP_PATTERNS):
            continue

        seen.add(title)

        # 补全相对路径
        if href.startswith('//'):
            href = 'https:' + href
        elif href.startswith('/'):
            href = SITE_BASE + href
        elif not href.startswith('http'):
            continue

        results.append(ScrapedItem(
            title=title,
            url=href,
            heat_score=0,
            summary='央视新闻',
        ))

        if len(results) >= _MAX_ITEMS:
            break
    return results
