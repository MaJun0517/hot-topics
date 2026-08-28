"""
采集-分析-推送编排层。

所有触发入口（API 视图 / 管理命令 / 定时任务）都调用这里的纯函数，
不再通过 subprocess 重入 Django。为后续改造为后台任务/定时采集预留了清晰边界：
  fetch_all()  → 并发采集 + 入库
  run_refresh() → 采集热榜 + 新闻漏斗 + AI 分析（analysis.py）
"""
from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import timedelta

from django.conf import settings
from django.utils import timezone

from myapp.models import HeatSnapshot, HotArticle, Platform, Source
from myapp.services.collectors import run_source
from myapp.services.collectors.base import CollectedItem


# ---------- 抓取 ----------

def _active_platforms(platform_slug: str | None = None) -> list[Platform]:
    """热榜模块的启用平台（news 分类走新闻漏斗，不进热点分析）。"""
    if platform_slug:
        return list(Platform.objects.filter(slug=platform_slug, is_active=True))
    return list(Platform.objects.filter(is_active=True, category='hot'))


def save_items(items: list[CollectedItem], platform: Platform) -> tuple[int, int]:
    """入库：按 source_url upsert + 下榜删除；记录 first_seen_at 与热度快照。

    - 新建文章写 first_seen_at；已存在保留。
    - item.content 写入 HotArticle.summary。
    - 每轮对每篇记录一条 HeatSnapshot（幂等：同 (article, captured_at) 跳过）。
    """
    if not items:
        return (0, 0)

    now = timezone.now()
    seen_urls: set[str] = set()
    created = updated = 0
    snap_rows: list[HeatSnapshot] = []

    for item in items:
        url = item.url
        if not url or url in seen_urls:
            continue
        seen_urls.add(url)
        defaults = {
            'title': item.title[:200],
            'summary': item.content,
            'heat_score': item.heat_score,
            'hot_level': item.hot_level,
            'is_pinned': item.is_pinned,
            'published_at': item.published_at or now,
        }
        obj, was_created = HotArticle.objects.update_or_create(
            platform=platform, source_url=url, defaults=defaults,
        )
        if was_created:
            obj.first_seen_at = now
            obj.save(update_fields=['first_seen_at'])
            created += 1
        else:
            updated += 1
        snap_rows.append(HeatSnapshot(article=obj, heat=item.heat_score, captured_at=now))

    # 批量写快照（幂等：uniq_article_captured_at + ignore_conflicts）
    HeatSnapshot.objects.bulk_create(snap_rows, ignore_conflicts=True)

    HotArticle.objects.filter(platform=platform).exclude(source_url__in=seen_urls).delete()
    return created, updated


def _collect_source(source: Source) -> tuple[list[CollectedItem], str | None]:
    """跑单个源的后端链，返回 (归一化条目, 错误)。

    run_source 内部已限速/重试；当整个后端链都失败（无兜底结果）时返回
    (items=[], err=消息)，由 fetch_all 区分「后端错误」与「确实无内容」。
    """
    return run_source(source)


def fetch_all(source_slug: str | None = None) -> dict:
    """并发采集所有启用的热榜源（news 分类源由 news.run_news_funnel 处理，不写 HotArticle）。"""
    sources = list(Source.objects.filter(is_active=True, platform__category='hot'))
    if source_slug:
        sources = [s for s in sources if s.slug == source_slug]

    result: dict = {'platforms': len(sources), 'created': 0, 'updated': 0,
                    'failed': [], 'skipped': []}
    if not sources:
        return result

    now = timezone.now()
    max_workers = max(1, min(len(sources), settings.COLLECT_MAX_WORKERS))
    with ThreadPoolExecutor(max_workers=max_workers) as executor:
        future_map = {executor.submit(_collect_source, s): s for s in sources}
        for future in as_completed(future_map):
            source = future_map[future]
            try:
                items, err = future.result()
            except Exception as e:  # noqa: BLE001
                result['failed'].append(source.slug)
                source.last_collected_at = now
                source.last_result = {'status': 'error', 'message': str(e)}
                source.save(update_fields=['last_collected_at', 'last_result'])
                continue
            if not items:
                if err:
                    result['failed'].append(source.slug)
                    source.last_collected_at = now
                    source.last_result = {'status': 'error', 'message': err}
                    source.save(update_fields=['last_collected_at', 'last_result'])
                else:
                    result['skipped'].append(source.slug)
                    source.last_collected_at = now
                    source.last_result = {'status': 'empty'}
                    source.save(update_fields=['last_collected_at', 'last_result'])
                continue
            created, updated = save_items(items, source.platform)
            result['created'] += created
            result['updated'] += updated
            source.last_collected_at = now
            source.last_result = {
                'status': 'ok',
                'created': created, 'updated': updated, 'count': len(items),
            }
            source.save(update_fields=['last_collected_at', 'last_result'])
    # 语义向量增量嵌入（best-effort，主线程执行不阻塞采集；覆盖 fetch_hot / run_refresh）
    try:
        from myapp.services.embeddings import embed_pending
        result['embeddings'] = embed_pending()
    except Exception as e:  # noqa: BLE001
        result['embeddings'] = {'error': str(e)}
    return result


# ---------- 一键刷新 ----------

def run_refresh() -> dict:
    """一键刷新：抓取(热榜+新闻) → 新闻漏斗 → AI 分析（同链路触发）。

    采集完成自动跟跑一次 AI 分析（趋势解读/关键词/情感/上升话题），
    快照落库（TrendAnalysis 恒保留最新 1 条）；LLM 失败已降级，不阻塞采集。
    飞书推送仍保持手动（push_report/push_news_digest 可手动调用）。
    """
    fetch_result = fetch_all()

    # 新闻漏斗（news 分类源 → NewsItem + 每日要闻）
    from myapp.services.news import run_news_funnel
    news_result = run_news_funnel()

    # AI 分析跟随采集自动触发（对刚采集到的数据重新解读）
    analysis_result = None
    try:
        from myapp.services import analysis
        payload = analysis.run_analysis()
        analysis.save_snapshot(payload)
        analysis_result = {
            'success': True,
            'generated_at': payload['generated_at'],
            'analyzed_count': payload.get('analyzed_count', 0),
        }
    except Exception as e:
        analysis_result = {'success': False, 'error': str(e)}

    # 语义向量增量嵌入已下沉到 fetch_all / run_news_funnel（覆盖 run_refresh / fetch_hot / fetch_news）；
    # 这里聚合两个子结果，保持 /api/refresh/ 返回结构兼容
    embeds = [r.get('embeddings') for r in (fetch_result, news_result) if r.get('embeddings')]
    if embeds:
        embed_result = {'embedded': sum(e.get('embedded', 0) for e in embeds)}
        if any('error' in e for e in embeds):
            embed_result['error'] = '部分嵌入失败'
    else:
        embed_result = None

    return {
        'fetch': fetch_result,
        'news': news_result,
        'analysis': analysis_result,
        'embeddings': embed_result,
    }


# ---------- 上升话题识别 ----------

def detect_rising_topics(
    window_hours: int = 6,
    min_growth_ratio: float = 0.5,
    top_n: int = 20,
) -> list[dict]:
    """识别上升话题：新上榜（first_seen 在窗口内）或最近快照显著升温。

    返回按上升分降序的列表，每项含 article/title/platform_slug/heat/growth_ratio。
    """
    now = timezone.now()
    cutoff = now - timedelta(hours=window_hours)
    scored: list[dict] = []

    # 新上榜（窗口内首次出现）—— 直接计入（仅热榜模块）
    new_articles = (
        HotArticle.objects.filter(platform__category='hot', first_seen_at__gte=cutoff)
        .select_related('platform')
    )
    for a in new_articles:
        scored.append({
            'article': a, 'title': a.title, 'platform_slug': a.platform.slug,
            'heat': a.heat_score, 'growth_ratio': None, 'first_seen_at': a.first_seen_at,
            'score': 2.0,
        })

    # 升温（最近两条快照显著增长）—— 且不是新上榜重复
    existing_ids = {d['article'].pk for d in scored}
    for a in (HotArticle.objects.filter(platform__category='hot')
              .exclude(pk__in=existing_ids).prefetch_related('heat_snapshots')):
        snaps = list(a.heat_snapshots.order_by('-captured_at')[:2])
        if len(snaps) < 2:
            continue
        prev, cur = snaps[1].heat, snaps[0].heat
        if prev <= 0:
            continue
        ratio = (cur - prev) / prev
        if ratio >= min_growth_ratio:
            scored.append({
                'article': a, 'title': a.title, 'platform_slug': a.platform.slug,
                'heat': cur, 'growth_ratio': ratio, 'first_seen_at': a.first_seen_at,
                'score': ratio,
            })

    # 同档位（如新上榜全为 score=2.0）按热度降序，避免顺序看似随机
    scored.sort(key=lambda d: (d['score'], d['heat']), reverse=True)
    return scored[:top_n]
