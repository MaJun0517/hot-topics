"""AnySearch 后端 — 关键词批量检索 + 全文提取（CLI）。

复用项目既有 AnySearch CLI（settings.ANYSEARCH_CLI）。
"""
from __future__ import annotations

import re
import subprocess
import sys
from pathlib import Path

from django.conf import settings

from myapp.services.collectors.base import BaseBackend, CollectedItem, extract_heat_num


def anysearch_fallback(
    query: str,
    domain: str = 'general',
    sub_domain: str = 'general.general',
    params: dict | None = None,
    max_results: int = 8,
) -> list[CollectedItem]:
    """调用 AnySearch CLI 搜索，解析为 CollectedItem 列表。"""
    cli = settings.ANYSEARCH_CLI
    if not cli or not Path(cli).is_file():
        return []

    cmd = [sys.executable, cli, 'search', query, '--max_results', str(max_results),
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


class AnySearchBackend(BaseBackend):
    name = 'anysearch'

    def fetch(self, source) -> list[CollectedItem]:
        query = (source.params or {}).get('query', '')
        if not query:
            return []
        domain = (source.params or {}).get('domain', 'general')
        sub_domain = (source.params or {}).get('sub_domain', 'general.general')
        return anysearch_fallback(query, domain=domain, sub_domain=sub_domain)
