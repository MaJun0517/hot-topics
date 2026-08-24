"""
数据采集公共基础设施 — 统一抓取结果模型 + 共享 HTTP 客户端 + 解析工具。

各平台抓取器只需实现 `fetch() -> list[ScrapedItem]`，上层通过
`scrapers.SCRAPER_REGISTRY` 调度，不感知具体平台差异。
"""
from __future__ import annotations

import re
import sys
import subprocess
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Any

import httpx
from django.conf import settings


# ---- 统一抓取结果 ----
# hot_level: 0=普通, 3=热, 5=爆（抖音 label 约定，其余平台填 0）
@dataclass
class ScrapedItem:
    title: str
    url: str
    heat_score: int = 0
    summary: str = ''
    hot_level: int = 0
    published_at: datetime | None = None


# ---- 共享 HTTP 客户端 ----
# 模块级单例：httpx.Client 的连接池可被多线程复用，避免每平台各建一个连接。
SESSION = httpx.Client(
    headers={
        'User-Agent': (
            'Mozilla/5.0 (Windows NT 10.0; Win64; x64) '
            'AppleWebKit/537.36 (KHTML, like Gecko) '
            'Chrome/120.0.0.0 Safari/537.36'
        ),
    },
    timeout=20,
    follow_redirects=True,
)


# ---- 通用解析工具 ----

def parse_liked_count(val: Any) -> int:
    """解析点赞数（可能是 '4万' 或 12345）"""
    if isinstance(val, (int, float)):
        return int(val)
    if isinstance(val, str):
        m = re.match(r'([\d.]+)\s*万', val)
        if m:
            return int(float(m.group(1)) * 10000)
        try:
            return int(val)
        except ValueError:
            pass
    return 0


def extract_heat_num(text: str) -> int:
    """从文本中提取热度数值（兼容 '12.5万' / '52341 热度'）"""
    m = re.search(r'([\d,]+\.?\d*)\s*万', text)
    if m:
        try:
            return int(float(m.group(1).replace(',', '')) * 10000)
        except ValueError:
            pass
    m = re.search(r'([\d,]+)\s*热度', text)
    if m:
        try:
            return int(m.group(1).replace(',', ''))
        except ValueError:
            pass
    return 0


# ---- AnySearch 兜底 ----

def anysearch_fallback(
    query: str,
    domain: str = 'general',
    sub_domain: str = 'general.general',
    params: dict | None = None,
) -> list[ScrapedItem]:
    """调用 AnySearch CLI 搜索，作为国内受限平台的兜底数据源。

    CLI 路径从 settings.ANYSEARCH_CLI 读取（默认 ~/.claude/skills/anysearch/...）。
    """
    cli = settings.ANYSEARCH_CLI
    if not cli or not Path(cli).is_file():
        return []

    cmd = [sys.executable, cli, 'search', query, '--max_results', '8',
           '--domain', domain, '--sub_domain', sub_domain]
    if params:
        cmd += ['--sdp', ','.join(f'{k}={v}' for k, v in params.items())]

    try:
        result = subprocess.run(
            cmd, capture_output=True, text=True, timeout=60,
            encoding='utf-8', errors='replace',
        )
    except (FileNotFoundError, subprocess.TimeoutExpired):
        return []

    if result.returncode != 0:
        return []

    return parse_anysearch_output(result.stdout)


def parse_anysearch_output(text: str) -> list[ScrapedItem]:
    """解析 AnySearch Markdown 输出"""
    items: list[ScrapedItem] = []
    blocks = re.split(r'\n###\s+\d+\.\s*', text)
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
            items.append(ScrapedItem(
                title=title[:200],
                url=url,
                heat_score=extract_heat_num('；'.join(snippet_parts)),
                summary='；'.join(snippet_parts),
            ))
    return items
