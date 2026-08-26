"""通用公开 JSON API 后端 — 配置驱动，一个后端吃所有 JSON 热榜接口。

`source.params` 结构：
  url          请求的 API 地址
  headers      附加请求头（dict，如 Referer / User-Agent）
  item_key     结果列表的 JSON 路径（点分），如 'data.realtime' / 'data.list'
  title_key    条目标题字段路径，如 'word' / 'title'
  heat_key     热度字段路径，如 'num' / 'stat.view'
  url_key      可选：条目里作为 URL 组成部分的字段（如 'bvid'）
  url_template URL 模板，支持 {title}（URL 编码的标题）与 {id}（url_key 字段原值）

示例：
  微博热搜: url=weibo.com/ajax/side/hotSearch, item_key=data.realtime,
            title_key=word, heat_key=num,
            url_template=https://s.weibo.com/weibo?q={title}
  B站热门: url=api.bilibili.com/x/web-interface/ranking/v2, item_key=data.list,
            title_key=title, heat_key=stat.view, url_key=bvid,
            url_template=https://www.bilibili.com/video/{id}
"""
from __future__ import annotations

from urllib.parse import quote

import httpx
from django.conf import settings

from myapp.services.collectors.base import BaseBackend, CollectedItem

UA = ('Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 '
      '(KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36')


def _get_path(data, path: str):
    """按点分路径取 dict 值；路径为空返回原值。"""
    if not path:
        return data
    for part in str(path).split('.'):
        if not isinstance(data, dict):
            return None
        data = data.get(part)
    return data


def parse_item_list(items_data: list, params: dict) -> list[CollectedItem]:
    """从条目列表归一化为 CollectedItem（public_api 与 playwright intercept 共享）。

    params 用 item 内的字段路径：title_key / heat_key / url_key / url_template。
    """
    url_template = params.get('url_template', '')
    url_key = params.get('url_key', '')
    # 置顶检测（配置驱动）：如抖音 word_type==14 是置顶 banner（无热度，仍保留并置顶展示）
    pinned_key = params.get('pinned_key', '')
    pinned_value = params.get('pinned_value')
    result: list[CollectedItem] = []
    for it in items_data:
        title = _get_path(it, params.get('title_key', 'title'))
        if not title:
            continue
        title = str(title)[:200]
        heat = int(_get_path(it, params.get('heat_key', 'heat')) or 0)
        is_pinned = bool(pinned_value is not None and _get_path(it, pinned_key) == pinned_value)
        if url_template:
            # {title} 截断到 40 字符再编码，避免搜索链接超长
            item_url = url_template.replace('{title}', quote(title[:40]))
            if '{id}' in url_template:
                item_url = url_template.replace('{id}', str(_get_path(it, url_key) or ''))
        else:
            item_url = str(_get_path(it, params.get('url_key', 'url')) or '')
        result.append(CollectedItem(title=title, url=item_url, heat_score=heat,
                                    is_pinned=is_pinned))
    return result


def fetch_public_api(source, timeout: int = 20) -> list[CollectedItem]:
    """按 source.params 抓取 JSON 热榜并归一化。失败/无数据返回 []。"""
    params = source.params or {}
    url = params.get('url', '')
    if not url:
        return []
    headers = dict(params.get('headers') or {})
    headers.setdefault('User-Agent', UA)

    try:
        r = httpx.get(url, headers=headers, timeout=timeout)
        r.raise_for_status()
        data = r.json()
    except Exception:  # noqa: BLE001 — 任何异常都优雅降级，让路由落到下一后端
        return []

    items_data = _get_path(data, params.get('item_key', ''))
    if not isinstance(items_data, list):
        return []
    return parse_item_list(items_data, params)


class PublicApiBackend(BaseBackend):
    name = 'public_api'

    def fetch(self, source) -> list[CollectedItem]:
        return fetch_public_api(source)


__all__ = ['fetch_public_api', 'parse_item_list', 'PublicApiBackend', '_get_path']
