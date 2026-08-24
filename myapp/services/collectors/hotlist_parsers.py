"""热榜页解析器 — 把渲染后的 Markdown/文本解析为 CollectedItem 列表。

设计目标：`iter_ranked_rows` 提供稳定的行级解析（`N. 标题  <热度>`，
标题与热度用 2+ 空格或制表符分隔），各平台解析器在其上做 URL 构造与
热度单位归一化。真实页面结构在 P1 验证阶段细化。
"""
from __future__ import annotations

import re
from urllib.parse import quote

from myapp.services.collectors.base import CollectedItem, extract_heat_num

_RANK_RE = re.compile(r'^(\d{1,4})\s*[\.、．.）\)]\s*(.+)$')


def iter_ranked_rows(text: str):
    """从文本中逐行提取 (rank, title, heat)。跳过标题行、空行与无有效热度的行。"""
    for raw in text.splitlines():
        line = raw.strip()
        if not line or line.startswith(('#', '|', '>')):
            continue
        m = _RANK_RE.match(line)
        if not m:
            continue
        rest = m.group(2).strip()
        parts = re.split(r'\s{2,}|\t', rest)
        title = parts[0].strip()
        if not title:
            continue
        heat = 0
        for token in parts[1:]:
            t = token.strip()
            h = extract_heat_num(t)
            if h <= 0:
                # 纯数字热度（如 '1234567'）回退解析
                try:
                    h = int(t.replace(',', ''))
                except ValueError:
                    pass
            if h > 0:
                heat = h
                break
        if heat <= 0:
            continue  # 无有效热度 → 该行不作为榜单条目
        yield int(m.group(1)), title, heat


def _build_items(rows, search_url_fn) -> list[CollectedItem]:
    items = []
    for _, title, heat in rows:
        items.append(CollectedItem(
            title=title[:200],
            url=search_url_fn(title),
            heat_score=heat,
            content='',
        ))
    return items


def parse_weibo_hotlist(md: str) -> list[CollectedItem]:
    return _build_items(
        iter_ranked_rows(md),
        lambda t: f'https://s.weibo.com/weibo?q={quote(t)}',
    )


def parse_baidu_hotlist(md: str) -> list[CollectedItem]:
    return _build_items(
        iter_ranked_rows(md),
        lambda t: f'https://www.baidu.com/s?wd={quote(t)}',
    )


def parse_toutiao_hotlist(md: str) -> list[CollectedItem]:
    return _build_items(
        iter_ranked_rows(md),
        lambda t: f'https://so.toutiao.com/search?keyword={quote(t)}',
    )


def parse_zhihu_hotlist(md: str) -> list[CollectedItem]:
    return _build_items(
        iter_ranked_rows(md),
        lambda t: f'https://www.zhihu.com/search?type=content&q={quote(t)}',
    )


_PARSERS = {
    'weibo-hot': parse_weibo_hotlist,
    'baidu-hot': parse_baidu_hotlist,
    'toutiao-hot': parse_toutiao_hotlist,
    'zhihu-hot': parse_zhihu_hotlist,
}


def get_hotlist_parser(slug: str):
    """按源 slug 返回解析器；未注册返回 None。"""
    return _PARSERS.get(slug)
