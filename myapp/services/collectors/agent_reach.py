"""Agent-Reach 后端 — 多平台读取/搜索（B站/油管/RSS等）。

调用 `agent-reach` CLI（settings.AGENT_REACH_CLI）。归一化：互动量取最大
（播放/点赞/评论/转发）映射 heat_score。
"""
from __future__ import annotations

import re
import subprocess
from pathlib import Path

from django.conf import settings

from myapp.services.collectors.base import BaseBackend, CollectedItem, parse_liked_count


def parse_agent_reach_output(text: str) -> list[CollectedItem]:
    """解析 agent-reach 的 Markdown 输出 → CollectedItem 列表。"""
    items: list[CollectedItem] = []
    blocks = re.split(r'\n\d+\.\s+', text)
    for block in blocks:
        lines = block.strip().split('\n')
        title = lines[0].strip() if lines else ''
        if not title or title.startswith(('#', '##')):
            continue
        # 标题行可能以 2+ 空格/tab 分隔出作者，仅保留标题部分
        title = re.split(r'\s{2,}|\t', title, maxsplit=1)[0].strip()
        url = ''
        content_parts: list[str] = []
        heat = 0
        for line in lines[1:]:
            s = line.strip().lstrip('- ').strip()
            m = re.match(r'URL:\s*(.+)', s, re.IGNORECASE)
            if m:
                url = m.group(1).strip()
                continue
            for key in ('播放', '点赞', '评论', '转发', 'views', 'likes', 'comments'):
                if key in s:
                    val = re.sub(rf'.*{key}[:\s]*', '', s).strip()
                    h = parse_liked_count(val.split()[0] if val else '0')
                    heat = max(heat, h)
                    break
            content_parts.append(s)
        if title and url:
            items.append(CollectedItem(
                title=title[:200],
                url=url,
                heat_score=heat,
                content='；'.join(content_parts),
            ))
    return items


class AgentReachBackend(BaseBackend):
    name = 'agent_reach'

    def fetch(self, source, timeout: int = 60) -> list[CollectedItem]:
        cli = settings.AGENT_REACH_CLI
        platform = (source.params or {}).get('platform', '')
        if not cli or not platform:
            return []
        if not Path(cli).is_file():
            return []
        cmd = [cli, 'read', platform, '--max', '20']
        try:
            result = subprocess.run(
                cmd, capture_output=True, text=True, timeout=timeout,
                encoding='utf-8', errors='replace',
            )
        except (FileNotFoundError, subprocess.TimeoutExpired):
            return []
        if result.returncode != 0:
            return []
        return parse_agent_reach_output(result.stdout)
