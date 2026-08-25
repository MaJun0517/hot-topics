"""AnySearch 后端 — 关键词批量检索 + 全文提取（CLI）。

作为各平台后端链的「末级兜底」：`query` 未配置时按平台名派生，
并用 `host_hints` 优先保留命中目标平台的条目，剔除聚合站等跑题内容。
subprocess 显式传 `ANYSEARCH_API_KEY` 到 env（加固；CLI 自身也会读 skill 目录 .env）。
"""
from __future__ import annotations

import os
import re
import subprocess
import sys
from pathlib import Path
from urllib.parse import urlparse

from django.conf import settings

from myapp.services.collectors.base import BaseBackend, CollectedItem, extract_heat_num

# 平台 slug → (默认兜底 query, domain)；domain 取 CLI available_domains 内的值
_PLATFORM_FALLBACK: dict[str, tuple[str, str]] = {
    'weibo': ('微博热搜', 'social_media'),
    'bilibili': ('B站热门 排行榜', 'social_media'),
    'baidu': ('百度实时热搜榜', 'general'),
    'zhihu': ('知乎热榜', 'social_media'),
    'toutiao': ('今日头条热榜', 'social_media'),
    'douyin': ('抖音热榜', 'social_media'),
    'youtube': ('YouTube trending 热门', 'general'),
}

# 平台 slug → 目标域名白名单（优先保留命中条目，防止兜底跑题）
_PLATFORM_HOST_HINTS: dict[str, list[str]] = {
    'weibo': ['weibo.com', 's.weibo.com'],
    'bilibili': ['bilibili.com'],
    'baidu': ['baidu.com', 'top.baidu.com'],
    'zhihu': ['zhihu.com'],
    'toutiao': ['toutiao.com', 'so.toutiao.com'],
    'douyin': ['douyin.com'],
    'youtube': ['youtube.com', 'youtu.be'],
}

# 防御性排除：聚合站等非目标域名
_BANNED_HOSTS = {'rebang.today', 'tophub.today'}


def _derive_query(source) -> tuple[str, str, str]:
    """按平台派生 (query, domain, sub_domain)；sub_domain 空 = 不传（API 用默认）。

    domain 空 = 通用网页搜索（CLI 省略 --domain）。sub_domain 仅在明确配置时传入，
    避免与 domain 不匹配（如 social_media 域不能带 general.general）。
    """
    slug = source.platform.slug
    if slug in _PLATFORM_FALLBACK:
        query, domain = _PLATFORM_FALLBACK[slug]
    else:
        query, domain = f'{source.platform.name} 热榜', 'general'
    return query, domain, ''


def _host_of(url: str) -> str:
    try:
        return urlparse(url).netloc.lower()
    except ValueError:
        return ''


def _filter_by_host(items: list[CollectedItem], hints: list[str] | None) -> list[CollectedItem]:
    """优先保留命中 host_hints 的条目；全部不命中才返回原列表（不空手）。"""
    if not hints:
        return items
    hits = [i for i in items if any(h in _host_of(i.url) for h in hints)]
    return hits if hits else items


def _is_junk_item(item: CollectedItem, query: str) -> bool:
    """过滤导航页/垃圾条目：过短标题、域名根路径、标题==query。"""
    title = item.title.strip()
    if not title or len(title) <= 2:
        return True
    if title == query.strip() or query.strip() in title:
        return True
    if not urlparse(item.url).path.strip('/'):
        return True  # 域名根路径（如 zhihu.com/ 首页）
    return False


def parse_anysearch_output(text: str) -> list[CollectedItem]:
    """解析 AnySearch Markdown 输出。"""
    items: list[CollectedItem] = []
    blocks = re.split(r'(?:\n|^)###\s+\d+\.\s*', text)
    for block in blocks:
        if not block.strip() or block.strip().startswith('##'):
            continue
        lines = block.strip().split('\n')
        title = lines[0].strip() if lines else ''
        url = ''
        snippet_parts: list[str] = []
        for line in lines[1:]:
            s = line.strip()
            m = re.match(r'-\s*\*\*URL\*\*\s*:\s*(.+)', s, re.IGNORECASE)
            if m:
                url = m.group(1).strip()
                continue
            if s.startswith('!['):
                continue
            if s.startswith('-'):
                snippet_parts.append(s.lstrip('-').strip())
        if title and url:
            items.append(CollectedItem(
                title=title[:200],
                url=url,
                heat_score=extract_heat_num('；'.join(snippet_parts)),
                content='；'.join(snippet_parts),
            ))
    return items


def anysearch_fallback(
    query: str,
    domain: str = '',
    sub_domain: str = '',
    sdp: dict | None = None,
    max_results: int = 8,
    host_hints: list[str] | None = None,
) -> list[CollectedItem]:
    """调用 AnySearch CLI 搜索，解析并过滤为 CollectedItem 列表。"""
    cli = settings.ANYSEARCH_CLI
    if not cli or not Path(cli).is_file():
        return []

    cmd = [sys.executable, cli, 'search', query,
           '--max_results', str(min(max_results, 10))]  # CLI 上限 10
    if domain:
        cmd += ['--domain', domain]
    if sub_domain:
        cmd += ['--sub_domain', sub_domain]
    if sdp:
        cmd += ['--sdp', ','.join(f'{k}={v}' for k, v in sdp.items())]

    env = os.environ.copy()
    if settings.ANYSEARCH_API_KEY:
        env['ANYSEARCH_API_KEY'] = settings.ANYSEARCH_API_KEY

    try:
        result = subprocess.run(
            cmd, capture_output=True, text=True, timeout=60,
            encoding='utf-8', errors='replace', env=env,
        )
    except (FileNotFoundError, subprocess.TimeoutExpired):
        return []
    if result.returncode != 0:
        return []
    items = parse_anysearch_output(result.stdout)

    # 过滤：剔除聚合站域名 / 导航页垃圾 / 标题==query 条目
    items = [
        i for i in items
        if _host_of(i.url) not in _BANNED_HOSTS and not _is_junk_item(i, query)
    ]
    return _filter_by_host(items, host_hints)


class AnySearchBackend(BaseBackend):
    name = 'anysearch'

    def fetch(self, source) -> list[CollectedItem]:
        params = source.params or {}
        query = params.get('query')
        if query:
            domain = params.get('domain', '')
            sub_domain = params.get('sub_domain', '')
        else:
            query, domain, sub_domain = _derive_query(source)
            domain = params.get('domain') or domain
            sub_domain = params.get('sub_domain') or sub_domain
        host_hints = params.get('host_hints') or _PLATFORM_HOST_HINTS.get(source.platform.slug)
        return anysearch_fallback(query, domain=domain, sub_domain=sub_domain,
                                  sdp=params.get('sdp'), host_hints=host_hints)
