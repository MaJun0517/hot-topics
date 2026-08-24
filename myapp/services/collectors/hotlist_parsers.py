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


_BAIDU_RANK_RE = re.compile(r'^\s*\[\s*(\d{1,3})\s+!\[')
_BAIDU_TITLE_RE = re.compile(r'^\[(.*?)\]\((https?://[^)]+)\)\s*$')


def parse_baidu_hotlist(md: str) -> list[CollectedItem]:
    """解析百度热搜渲染后的 markdown（Crawl4AI 输出）。

    结构（每项）：`[ N  ![](...) ]` 排名行 → 独立整数行 = 热度 →
    `[ 标题  热/新 ](搜索链接)`。置顶项（无排名号）跳过。
    """
    items: list[CollectedItem] = []
    lines = md.splitlines()
    n = len(lines)
    i = 0
    while i < n:
        m = _BAIDU_RANK_RE.match(lines[i])
        if not m:
            i += 1
            continue
        heat = 0
        title = ''
        url = ''
        j = i + 1
        while j < n and not _BAIDU_RANK_RE.match(lines[j]):
            s = lines[j].strip()
            if not title:
                tm = _BAIDU_TITLE_RE.match(s)
                if tm:
                    title = re.sub(r'\s+(热|新|荐|爆)\s*$', '', tm.group(1)).strip()
                    url = tm.group(2)
            if not heat and s.isdigit():
                heat = int(s)
            j += 1
        if title and url:
            items.append(CollectedItem(title=title[:200], url=url, heat_score=heat))
        i = j
    return items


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
