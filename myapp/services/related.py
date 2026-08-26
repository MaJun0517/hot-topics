"""相关推荐：AI 关键词 + 标题分词交集，同平台/热度档加分。"""
from datetime import timedelta

import jieba
from django.utils import timezone

from myapp.models import HotArticle


def _tokens_of(a: HotArticle) -> set[str]:
    kw = set(a.ai_keywords or [])
    kw |= {t.strip() for t in jieba.cut(a.title) if t.strip()}
    return kw


def get_related_articles(article: HotArticle, top_n: int = 8) -> list[HotArticle]:
    """候选限最近 7 天，避免全表遍历；无交集时回落同平台最热。"""
    cutoff = timezone.now() - timedelta(days=7)
    candidates = (HotArticle.objects.select_related('platform')
                  .filter(created_at__gte=cutoff)
                  .exclude(pk=article.pk))

    seed = _tokens_of(article)
    scored: list[tuple[float, HotArticle]] = []
    for a in candidates.iterator(chunk_size=500):
        overlap = len(seed & _tokens_of(a))
        if overlap == 0:
            continue
        score = overlap * 10.0
        if a.platform_id == article.platform_id:
            score += 5.0
        score += max(0.0, 5.0 - abs(a.heat_score - article.heat_score) / 10000.0)
        scored.append((score, a))

    scored.sort(key=lambda x: x[0], reverse=True)
    if not scored:
        return list(HotArticle.objects.select_related('platform')
                    .filter(platform=article.platform)
                    .exclude(pk=article.pk)
                    .order_by('-heat_score')[:top_n])
    return [a for _, a in scored[:top_n]]
