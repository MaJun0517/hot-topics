"""AI 工具实现 — 查询热点数据 / 采集状态 / 编排动作。"""
from __future__ import annotations

from datetime import timedelta

from django.db.models import Q
from django.utils import timezone

from myapp.models import HotArticle, Source
from myapp.services import ingest


def _serialize_article(a) -> dict:
    return {'id': a.id, 'title': a.title, 'platform': a.platform.slug,
            'heat': a.heat_score, 'hot_level': a.hot_level, 'summary': a.summary[:200],
            'url': a.source_url, 'keywords': a.ai_keywords or []}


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
    qs = qs.order_by(sort)
    start = (max(int(page), 1) - 1) * int(page_size)
    items = list(qs[start:start + int(page_size)])
    return {'count': len(items), 'page': page, 'items': [_serialize_article(a) for a in items]}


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
    """一键刷新（采集+分析+飞书）。"""
    return ingest.run_refresh()


def push_feishu() -> dict:
    from myapp.services.feishu import push_report
    return {'pushed': push_report()}
