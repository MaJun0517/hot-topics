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


# ---- 抖音热榜（firecrawl / crawl4ai 渲染 markdown，实测结构）----
# 两种渲染器的块顺序一致：排名行 → `[标题](url)`（可带尾部图标）→ 热度行。
#   firecrawl：`- N` / 前 3 名 `- ![](...hot_topN.svg)` → `[**标题**](url)` → `11281.4K热度`
#   crawl4ai：`* N` / 前 3 名 `* ![](.../hot_topN.svg)` → `### [标题](url)![](...)` → `1211.8万热度`
# 统一匹配 `[标题](url)`，标题剥掉 `**` 粗体标记；顶部无热度置顶 banner 自然跳过。
_DY_LINK_RE = re.compile(
    r'^\s*(?:#+\s*)?\[(?P<title>.+?)\]\((?P<url>https://www\.douyin\.com/hot/[^)]+)\)'
)
_DY_HEAT_RE = re.compile(r'([\d,]+\.?\d*)\s*([K万]?)\s*热度')


def _douyin_heat(text: str) -> int:
    """解析抖音热度（'11281.4K热度' = 11281400 / '3.5万热度' = 35000）。"""
    m = _DY_HEAT_RE.search(text)
    if not m:
        return 0
    val = float(m.group(1).replace(',', ''))
    unit = m.group(2)
    if unit == 'K':
        return int(val * 1000)
    if unit == '万':
        return int(val * 10000)
    return int(val)


def parse_douyin_hotlist(md: str) -> list[CollectedItem]:
    """解析抖音热榜渲染 markdown（firecrawl waitFor=8000 / crawl4ai timeout 实测结构）。

    每条块顺序：排名行 → `[标题](douyin.com/hot/...URL)` → `热度` 行，
    块之间有空行。标题行置 pending，直到遇到真实热度行才消费（消费后清空）；
    空行/排名行不清 pending，避免被中间空行打断。置顶 banner（无热度）被下一
    条标题覆盖，自然跳过。
    """
    items: list[CollectedItem] = []
    pending: tuple[str, str] | None = None
    for raw in md.splitlines():
        line = raw.strip()
        m = _DY_LINK_RE.match(line)
        if m:
            title = re.sub(r'^\*\*|\*\*$', '', m.group('title').strip()).strip()
            pending = (title, m.group('url'))
            continue
        if pending:
            heat = _douyin_heat(line)
            if heat > 0:
                title, url = pending
                items.append(CollectedItem(title=title[:200], url=url, heat_score=heat))
                pending = None
    return items


_PARSERS = {
    'weibo-hot': parse_weibo_hotlist,
    'baidu-hot': parse_baidu_hotlist,
    'toutiao-hot': parse_toutiao_hotlist,
    'zhihu-hot': parse_zhihu_hotlist,
    'douyin-hot': parse_douyin_hotlist,
}


def get_hotlist_parser(slug: str):
    """按源 slug 返回解析器；未注册返回 None。"""
    return _PARSERS.get(slug)
