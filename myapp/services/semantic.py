"""语义检索服务 — pgvector 余弦相似度，检索 HotArticle / NewsItem 历史内容。

供 AI 工作台 semantic_search 工具与 /api/search/semantic/ 端点共用。
"""
from __future__ import annotations

from django.db.models import Max

from myapp.models import HotArticle, NewsItem, Source

_MAX_N = 20


def _last_collected_at() -> str | None:
    """源级最近采集时间（不随过滤子集变化；自带助手，避免与 tools.py 循环导入）。"""
    latest = Source.objects.filter(is_active=True).aggregate(m=Max('last_collected_at'))['m']
    return latest.isoformat() if latest else None


def _serialize_hot(a, distance) -> dict:
    return {'id': a.id, 'kind': 'hot', 'title': a.title, 'url': a.source_url,
            'platform': a.platform.slug, 'heat': a.heat_score,
            'summary': (a.summary or '')[:200], 'distance': round(float(distance), 4)}


def _serialize_news(n, distance) -> dict:
    return {'id': n.id, 'kind': 'news', 'title': n.title, 'url': n.source_url,
            'platform': n.source_name, 'heat': n.heat_score,
            'importance': n.ai_importance, 'summary': (n.ai_summary or '')[:200],
            'distance': round(float(distance), 4)}


def semantic_search(query: str, top_n: int = 10, source: str = 'all') -> dict:
    """按语义相关度检索历史热点/资讯（distance 越小越相关）。source: all/hot/news。"""
    from pgvector.django import CosineDistance

    from myapp.services.embeddings import embed_text, model_available, model_slug

    base = {'last_collected_at': _last_collected_at()}
    if not model_available():
        return {'count': 0, 'error': '语义检索未启用（embedding 模型未安装或 EMBEDDINGS_ENABLED=False）',
                'items': [], **base}
    query = (query or '').strip()
    if not query:
        return {'count': 0, 'error': '缺少查询内容', 'items': [], **base}
    qv = embed_text(query)
    if qv is None:
        return {'count': 0, 'error': '语义向量生成失败', 'items': [], **base}

    top_n = min(max(int(top_n or 10), 1), _MAX_N)
    slug = model_slug()
    scored: list[tuple[dict, float]] = []

    if source in ('all', 'hot'):
        qs = (HotArticle.objects.select_related('platform')
              .filter(embedding__isnull=False, embedding_model=slug))
        for a in qs.annotate(distance=CosineDistance('embedding', qv)).order_by('distance')[:top_n]:
            scored.append((_serialize_hot(a, a.distance), float(a.distance)))
    if source in ('all', 'news'):
        qs = NewsItem.objects.filter(embedding__isnull=False, embedding_model=slug)
        for n in qs.annotate(distance=CosineDistance('embedding', qv)).order_by('distance')[:top_n]:
            scored.append((_serialize_news(n, n.distance), float(n.distance)))

    scored.sort(key=lambda x: x[1])
    items = [r[0] for r in scored[:top_n]]
    return {'count': len(items), 'items': items, **base}
