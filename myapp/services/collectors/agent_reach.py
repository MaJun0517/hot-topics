"""Agent-Reach 后端 — 直连底层工具的多平台读取（RSS / 油管）。

原实现假设 `agent-reach read <platform>` CLI（1.5.0 无此命令）已废弃。
现直接调用底层工具：
  - RSS：feedparser 解析 `params.urls`（多 feed，逐个隔离）
  - 油管：yt_dlp 拉取趋势/频道列表（extract_flat 只取元数据，不需 ffmpeg）

归一化统一为 `base.CollectedItem`。
"""
from __future__ import annotations

import re

import httpx
import feedparser
import yt_dlp
from datetime import datetime, timezone

from myapp.services.collectors.base import BaseBackend, CollectedItem

_DEFAULT_UA = (
    'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 '
    'Chrome/125.0 Safari/537.36'
)
_MAX_PER_FEED = 20


def _rss_dt(published_parsed) -> datetime | None:
    """feedparser struct_time（UTC）→ aware datetime；缺失返回 None。"""
    if not published_parsed:
        return None
    try:
        return datetime(*published_parsed[:6], tzinfo=timezone.utc)
    except (ValueError, TypeError):
        return None


def _feed_urls(source) -> list[str]:
    params = source.params or {}
    urls = params.get('urls') or []
    if isinstance(urls, str):
        urls = [urls]
    if params.get('url'):
        urls = list(urls) + [params['url']]
    return [u for u in urls if u]


_GH_RELEASE_RE = re.compile(r'https?://github\.com/([^/]+)/([^/]+)/releases/tag/(.+)')


def _gh_release_title(entry) -> str | None:
    """GitHub releases.atom 标题是裸版本号（'v3.3.1'），重写为 '<repo> <tag>: <首个变更>'。"""
    link = entry.get('link') or ''
    m = _GH_RELEASE_RE.match(link)
    if not m:
        return None
    repo = m.group(2)
    tag = m.group(3)
    summary = entry.get('summary') or ''
    li = re.search(r'<li>([^<]*(?:<[^>]+>[^<]*)*)</li>', summary)
    detail = re.sub(r'<[^>]+>', '', li.group(1)).strip() if li else ''
    title = f'{repo} {tag}'
    if detail:
        title += f': {detail}'
    return title[:200]


def parse_feed_urls(
    urls: list[str],
    max_per_feed: int = _MAX_PER_FEED,
    timeout: int = 30,
) -> list[CollectedItem]:
    """抓取多个 RSS/Atom URL，单 feed 失败隔离；agent_reach 与 rsshub 后端复用。

    GitHub releases.atom 的条目标题是裸版本号，自动重写为可读标题。
    """
    items: list[CollectedItem] = []
    for url in urls:
        is_gh_release = '/releases.atom' in url
        try:
            r = httpx.get(url, timeout=timeout, follow_redirects=True,
                          headers={'User-Agent': _DEFAULT_UA})
            r.raise_for_status()
            parsed = feedparser.parse(r.content)
        except Exception:  # noqa: BLE001 — 单 feed 失败隔离
            continue
        for entry in parsed.entries[:max_per_feed]:
            title = (entry.get('title') or '').strip()
            link = (entry.get('link') or '').strip()
            if not title or not link:
                continue
            if is_gh_release:
                better = _gh_release_title(entry)
                if better:
                    title = better
            items.append(CollectedItem(
                title=title[:200],
                url=link,
                heat_score=0,
                content=(entry.get('summary') or '')[:500],
                published_at=_rss_dt(entry.get('published_parsed')),
            ))
    return items


def fetch_feed(source, timeout: int = 30) -> list[CollectedItem]:
    """抓取 RSS/Atom 订阅（params.urls 多 feed），单 feed 失败不中断其它。"""
    return parse_feed_urls(_feed_urls(source), timeout=timeout)


def fetch_youtube(source, timeout: int = 30) -> list[CollectedItem]:
    """抓取油管趋势/视频列表（yt_dlp extract_flat，只取元数据）。"""
    url = (source.params or {}).get('url') or 'https://www.youtube.com/feed/trending'
    ydl_opts = {
        'quiet': True,
        'no_warnings': True,
        'skip_download': True,
        'extract_flat': True,
        'socket_timeout': min(timeout, 8),  # 油管被墙时快速失败，别拖慢整轮刷新
        'retries': 1,
        'noplaylist': True,
        'ignoreerrors': True,
    }
    try:
        with yt_dlp.YoutubeDL(ydl_opts) as ydl:
            info = ydl.extract_info(url, download=False)
    except Exception:  # noqa: BLE001 — best-effort：油管不可达/被墙时优雅返回空
        return []
    entries = info.get('entries') or []
    items: list[CollectedItem] = []
    for e in entries[:_MAX_PER_FEED]:
        if not e:
            continue
        title = (e.get('title') or '').strip()
        link = (e.get('webpage_url') or e.get('url') or '').strip()
        if not title or not link:
            continue
        items.append(CollectedItem(
            title=title[:200],
            url=link,
            heat_score=0,
            content='',
        ))
    return items


class AgentReachBackend(BaseBackend):
    name = 'agent_reach'

    def fetch(self, source, timeout: int = 30) -> list[CollectedItem]:
        if source.source_type == source.SourceType.RSS:
            return fetch_feed(source, timeout=timeout)
        if (source.params or {}).get('mode') == 'youtube':
            return fetch_youtube(source, timeout=timeout)
        return []
