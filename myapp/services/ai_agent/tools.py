"""AI 工具实现 — 查询热点数据 / 采集状态 / 编排动作。"""
from __future__ import annotations

import ipaddress
import re
import socket
from datetime import timedelta
from urllib.parse import urlparse

import feedparser
import httpx

from django.db.models import Max, Q
from django.utils import timezone

from myapp.models import HotArticle, NewsItem, Source
from myapp.services import ingest, semantic


def _serialize_article(a) -> dict:
    return {'id': a.id, 'title': a.title, 'platform': a.platform.slug,
            'heat': a.heat_score, 'hot_level': a.hot_level, 'summary': a.summary[:200],
            'url': a.source_url, 'keywords': a.ai_keywords or []}


def _serialize_news(n) -> dict:
    return {'id': n.id, 'title': n.title, 'source': n.source_name, 'url': n.source_url,
            'importance': n.ai_importance, 'summary': n.ai_summary,
            'cluster_size': n.cluster_size, 'published_at': n.published_at}


# 可排序字段白名单：LLM 传错字段会导致 order_by 抛 FieldError 整轮报错，这里拦截兜底
_SORTABLE_HOT = {'heat_score', 'published_at', 'updated_at', 'created_at', 'first_seen_at', 'title', 'id', 'hot_level'}
_SORTABLE_NEWS = {'ai_importance', 'published_at', 'heat_score', 'cluster_size', 'id', 'created_at'}
_MAX_PAGE_SIZE = 100


def _safe_sort(sort, allowed, default='-heat_score'):
    s = (sort or '').strip()
    if not s:
        return default
    neg = s.startswith('-')
    field = s[1:] if neg else s
    if field not in allowed:
        return default  # 非法字段 → 用默认排序（保留默认方向，如热度降序）
    return ('-' if neg else '') + field


def _cap_page_size(page_size):
    try:
        return min(max(int(page_size), 1), _MAX_PAGE_SIZE)
    except (TypeError, ValueError):
        return 10


def _is_private_ip(ip: str) -> bool:
    """判定 IP 是否属于回环/内网/链路本地/保留段（含 IPv6）。"""
    try:
        addr = ipaddress.ip_address(ip.split('%')[0])
    except ValueError:
        return False
    return (addr.is_private or addr.is_loopback or addr.is_link_local
            or addr.is_reserved or addr.is_multicast or addr.is_unspecified)


# 云 metadata / 内部保留主机名（防经 rss_read/web_lookup 探测内网与云元数据）
_METADATA_HOSTS = {'metadata', 'metadata.google.internal', 'instance-data',
                   'instance-data.ec2.internal', 'instance-data.aws.internal'}


def _validate_url(url: str) -> str | None:
    """校验外部 URL 防 SSRF：仅 http/https、拒绝回环/内网/链路本地/云 metadata。

    主机名（含 IP 字面量）先做格式检查，再 DNS 解析核对所有 IP（防 rebinding）。
    返回 None=安全；否则返回拒绝原因。DNS 解析失败视为不可用（请求本也会失败）。
    """
    url = (url or '').strip()
    try:
        parsed = urlparse(url)
    except ValueError:
        return f'无法解析的 URL：{url}'
    if parsed.scheme not in ('http', 'https'):
        return f'仅支持 http/https，收到协议：{parsed.scheme or "无"}'
    host = (parsed.hostname or '').rstrip('.')
    if not host:
        return f'URL 缺少主机名：{url}'
    low = host.lower()
    if (low == 'localhost' or low.endswith('.localhost')
            or low.endswith('.internal') or low.endswith('.local')
            or low in _METADATA_HOSTS):
        return f'拒绝访问内部主机：{host}'
    if _is_private_ip(host):
        return f'拒绝访问私有/内网地址：{host}'
    # 防 DNS rebinding：解析主机名，逐一核对解析出的 IP
    try:
        infos = socket.getaddrinfo(host, None)
    except socket.gaierror:
        return f'无法解析主机名：{host}'
    for info in infos:
        ip = info[4][0]
        if _is_private_ip(ip):
            return f'拒绝访问私有/内网地址：{host}（{ip}）'
    return None


def _source_freshness(platform=None, news=False) -> str | None:
    """源级最近采集时间（Source.last_collected_at），不随查询过滤子集变化。

    热点按平台（或不限）；资讯按 news 分类源整体取最近一次采集。
    相比旧的 Max(updated_at/published_at) 过滤子集口径，冷门关键词不再误判"数据过期"。
    """
    qs = Source.objects.filter(is_active=True)
    if news:
        qs = qs.filter(platform__category='news')
    elif platform:
        qs = qs.filter(platform__slug=platform)
    latest = qs.aggregate(m=Max('last_collected_at'))['m']
    return latest.isoformat() if latest else None


def query_hot_topics(platform=None, keyword=None, heat_min=0, days=None, sort='-heat_score', page=1, page_size=10) -> dict:
    qs = HotArticle.objects.select_related('platform')
    if platform:
        qs = qs.filter(platform__slug=platform)
    if keyword:
        qs = qs.filter(Q(title__icontains=keyword) | Q(summary__icontains=keyword))
    if heat_min:
        qs = qs.filter(heat_score__gte=heat_min)
    if days:
        qs = qs.filter(published_at__gte=timezone.now() - timedelta(days=days))
    page_size = _cap_page_size(page_size)
    qs = qs.order_by(_safe_sort(sort, _SORTABLE_HOT, default='-heat_score'))
    # 数据时效：源级最近采集时间（Source.last_collected_at），供 LLM 判断数据是否过期；
    # 不随过滤子集变化，冷门关键词不再因空结果误判"数据过期"
    last_collected_at = _source_freshness(platform=platform)
    start = (max(int(page), 1) - 1) * page_size
    items = list(qs[start:start + page_size])
    return {'count': len(items), 'page': page,
            'last_collected_at': last_collected_at,
            'items': [_serialize_article(a) for a in items]}


def get_news_digest(top_n=12) -> dict:
    """今日要闻：NewsItem.is_digest 按 AI 重要度排序。"""
    qs = NewsItem.objects.filter(is_digest=True)
    items = list(qs.order_by('-ai_importance', '-heat_score')[:min(int(top_n), _MAX_PAGE_SIZE)])
    last_collected_at = _source_freshness(news=True)
    return {'count': len(items), 'last_collected_at': last_collected_at,
            'items': [_serialize_news(n) for n in items]}


def query_news(keyword=None, source=None, days=None, sort='-ai_importance', page=1, page_size=10) -> dict:
    """查询资讯流（NewsItem），支持按关键词/来源/最近N天过滤。"""
    qs = NewsItem.objects.all()
    if keyword:
        qs = qs.filter(Q(title__icontains=keyword) | Q(content__icontains=keyword))
    if source:
        qs = qs.filter(source_name__icontains=source)
    if days:
        qs = qs.filter(published_at__gte=timezone.now() - timedelta(days=days))
    page_size = _cap_page_size(page_size)
    qs = qs.order_by(_safe_sort(sort, _SORTABLE_NEWS, default='-ai_importance'))
    last_collected_at = _source_freshness(news=True)
    start = (max(int(page), 1) - 1) * page_size
    items = list(qs[start:start + page_size])
    return {'count': len(items), 'page': page,
            'last_collected_at': last_collected_at,
            'items': [_serialize_news(n) for n in items]}


def get_rising_topics(days=6, top_n=20) -> dict:
    rising = ingest.detect_rising_topics(window_hours=days * 24, top_n=top_n)
    return {'items': [
        {'title': r['title'], 'platform': r['platform_slug'], 'heat': r['heat'],
         'growth_ratio': r['growth_ratio'], 'first_seen_at': r['first_seen_at'].isoformat() if r['first_seen_at'] else None}
        for r in rising
    ]}


def get_collection_status() -> dict:
    sources = Source.objects.select_related('platform').filter(is_active=True).order_by('sort_order')
    return {'sources': [
        {'slug': s.slug, 'name': s.name, 'platform': s.platform.slug, 'backend_chain': s.backend_chain,
         'last_collected_at': s.last_collected_at, 'last_result': s.last_result}
        for s in sources
    ]}


def get_trend_overview(platform=None) -> dict:
    from myapp.services.trends import trend_overview
    return trend_overview(platform)


def trigger_refresh() -> dict:
    """一键刷新（采集 + 新闻漏斗 + AI 分析；不推送飞书，推送需单独工具）。"""
    return ingest.run_refresh()


def push_feishu(report_type: str = 'report', recipient: str | None = None,
                recipient_type: str = 'user') -> dict:
    """推送飞书交互卡片（速报/要闻，默认发 FEISHU_USER_ID，可指定接收人/群）。"""
    from myapp.services.feishu import do_push
    result = do_push(report_type, recipient, recipient_type, 'card')
    return {
        'pushed': result['ok'],
        'report_type': result['report_type'],
        'recipient': result['recipient'],
        'recipient_type': result['recipient_type'],
        'status': result['message'],
        'message_id': result['message_id'],
    }


def web_lookup(url: str, max_chars: int = 6000) -> dict:
    """Jina Reader 抓网页正文为 Markdown 文本。"""
    reason = _validate_url(url)
    if reason:
        return {'text': '', 'error': f'URL 校验未通过：{reason}', '_untrusted': True}
    try:
        r = httpx.get(f'https://r.jina.ai/{url}', timeout=15, follow_redirects=True)
        if r.status_code != 200:
            return {'text': '', 'error': f'HTTP {r.status_code}', '_untrusted': True}
        text = r.text[:int(max_chars)]
        return {'text': text, 'url': url, 'via': 'jina', '_untrusted': True}
    except httpx.HTTPError as e:
        return {'text': '', 'error': str(e), '_untrusted': True}


def _strip_tags(s: str) -> str:
    return re.sub(r'<[^>]+>', '', s or '').strip()


def platform_search(platform: str, keyword: str, limit: int = 5) -> dict:
    """按平台搜索公开接口：bilibili / v2ex。"""
    platform = (platform or '').lower()
    if platform == 'bilibili':
        try:
            r = httpx.get('https://api.bilibili.com/x/web-interface/wbi/search/type',
                          params={'search_type': 'video', 'keyword': keyword, 'page': 1},
                          timeout=10)
            if r.status_code != 200:
                return {'items': [], 'error': f'HTTP {r.status_code}', '_untrusted': True}
            body = r.json()
        except (httpx.HTTPError, ValueError):
            return {'items': [], 'error': '请求失败或非 JSON 响应', '_untrusted': True}
        code = body.get('code')
        if code != 0:
            msg = body.get('message') or ''
            return {'items': [], 'error': f'bilibili code {code}' + (f': {msg}' if msg else ''),
                    '_untrusted': True}
        data = (body.get('data') or {}).get('result') or []
        return {'items': [{'title': _strip_tags(v.get('title')), 'url': f'https://www.bilibili.com/video/{v.get("bvid")}',
                           'author': v.get('author', '')} for v in data[:int(limit)]],
                '_untrusted': True}
    if platform == 'v2ex':
        try:
            r = httpx.get('https://www.v2ex.com/api/topics/hot.json', timeout=10)
            if r.status_code != 200:
                return {'items': [], 'error': f'HTTP {r.status_code}', '_untrusted': True}
            body = r.json()
        except (httpx.HTTPError, ValueError):
            return {'items': [], 'error': '请求失败或非 JSON 响应', '_untrusted': True}
        if not isinstance(body, list):
            return {'items': [], 'error': '响应格式异常', '_untrusted': True}
        return {'items': [{'title': t.get('title'), 'url': t.get('url'),
                           'replies': t.get('replies', 0)} for t in body[:int(limit)]],
                '_untrusted': True}
    return {'items': [], 'error': f'不支持的平台 {platform}', '_untrusted': True}


def rss_read(feed_url: str, limit: int = 10) -> dict:
    """解析 RSS/Atom 源。"""
    reason = _validate_url(feed_url)
    if reason:
        return {'items': [], 'error': f'URL 校验未通过：{reason}', '_untrusted': True}
    feed = feedparser.parse(feed_url)
    return {'items': [
        {'title': e.get('title', ''), 'url': e.get('link', ''),
         'summary': (e.get('summary') or '')[:200], 'published': e.get('published', '')}
        for e in feed.entries[:int(limit)]
    ], '_untrusted': True}


def semantic_search(query: str, top_n: int = 10, source: str = 'all') -> dict:
    """语义检索历史热点/资讯（按语义相关度，distance 越小越相关）。"""
    return semantic.semantic_search(query=query, top_n=top_n, source=source)
