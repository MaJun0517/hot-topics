"""趋势概览聚合 — 从 views 抽取，供 API 与 AI 工具共用。

优先读最新 `TrendAnalysis` 快照（趋势解读置顶 + 加权词云 + 情感）；无快照时
回退文章级聚合（兼容旧 `ai_summary` 数据）。返回 dict（articles 经
`HotArticleListSerializer` 序列化）。
"""
from __future__ import annotations

from myapp.models import HotArticle, TrendAnalysis
from myapp.serializers import HotArticleListSerializer
from myapp.services.analysis import insight_text

_DEFAULT_SENTIMENT = {'positive': 0, 'neutral': 0, 'negative': 0}


def _top_articles(platform_slug: str | None) -> list:
    qs = HotArticle.objects.select_related('platform')
    if platform_slug:
        qs = qs.filter(platform__slug=platform_slug)
    return HotArticleListSerializer(qs.order_by('-heat_score')[:5], many=True).data


def trend_overview(platform_slug: str | None = None) -> dict:
    """跨平台 AI 分析概览聚合。"""
    snapshot = TrendAnalysis.objects.first()
    if snapshot is not None:
        payload = snapshot.payload
        text = insight_text(payload.get('trend_insight') or {})
        return {
            'platform': platform_slug,
            'analyzed_count': payload.get('analyzed_count', 0),
            'top_keywords': [k['name'] for k in payload.get('keywords', [])][:15],
            'sentiment': payload.get('sentiment', dict(_DEFAULT_SENTIMENT)),
            'trend_summaries': [text] if text else [],
            'articles': _top_articles(platform_slug),
        }

    # ---- 无快照：回退旧文章级聚合（兼容历史数据）----
    qs = HotArticle.objects.select_related('platform').filter(
        ai_analyzed_at__isnull=False
    )
    if platform_slug:
        qs = qs.filter(platform__slug=platform_slug)

    top_articles = qs.order_by('-heat_score')[:20]

    # 汇总关键词
    all_keywords: list[str] = []
    sentiment_counts = dict(_DEFAULT_SENTIMENT)
    ai_summaries: list[str] = []

    for a in top_articles:
        for kw in (a.ai_keywords or []):
            if kw not in all_keywords:
                all_keywords.append(kw)
        if a.ai_sentiment in sentiment_counts:
            sentiment_counts[a.ai_sentiment] += 1

    # 从所有已分析文章中收集 LLM 趋势摘要（含非 Top20 文章）
    for a in qs.exclude(ai_summary='').order_by('-heat_score'):
        summary = a.ai_summary.strip()
        if summary and summary not in ai_summaries:
            ai_summaries.append(summary)

    # 跨平台洞察置顶：优先结构化字段，兼容旧数据的前缀协议
    cross_platform = qs.filter(ai_summary_type='cross').order_by('-heat_score').first()
    if cross_platform is None:
        cross_platform = qs.filter(ai_summary__startswith='[Cross').order_by('-heat_score').first()
    if cross_platform:
        cross_text = cross_platform.ai_summary.strip()
        if cross_text in ai_summaries:
            ai_summaries.remove(cross_text)
        ai_summaries.insert(0, cross_text)

    return {
        'platform': platform_slug,
        'analyzed_count': len(top_articles),
        'top_keywords': all_keywords[:15],
        'sentiment': sentiment_counts,
        'trend_summaries': ai_summaries,
        'articles': HotArticleListSerializer(top_articles[:5], many=True).data,
    }
