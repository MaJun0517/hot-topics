"""
采集-分析-推送编排层。

所有触发入口（API 视图 / 管理命令 / 定时任务）都调用这里的纯函数，
不再通过 subprocess 重入 Django。为后续改造为后台任务/定时采集预留了清晰边界：
  fetch_all()  → 并发采集 + 入库
  analyze_all() → jieba 关键词/情感 + 可选 LLM 趋势摘要
  run_refresh() → fetch → analyze(含LLM) → 飞书推送
"""
from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import timedelta

from django.conf import settings
from django.utils import timezone

from myapp.models import HeatSnapshot, HotArticle, Platform, Source
from myapp.services.ai import (
    analyze_article,
    generate_cross_platform_insight,
    generate_trend_summary,
    llm_enabled,
)
from myapp.services.collectors import run_source
from myapp.services.collectors.base import CollectedItem, fetch_og_image

# 文章级分析范围：每平台取热度 Top10
PLATFORM_TOP_N = 10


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
            'published_at': item.published_at or now,
        }
        if item.cover_image:
            defaults['cover_image'] = item.cover_image
        obj, was_created = HotArticle.objects.update_or_create(
            platform=platform, source_url=url, defaults=defaults,
        )
        if was_created:
            obj.first_seen_at = now
            fields = ['first_seen_at']
            if not obj.cover_image:
                img = fetch_og_image(url)   # 仅新建文章尽力抓取，失败返回 None
                if img:
                    obj.cover_image = img
                    fields.append('cover_image')
            obj.save(update_fields=fields)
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
    return result


# ---------- AI 分析 ----------

def _generate_llm_trends(platforms: list[Platform]) -> int:
    """LLM 趋势摘要：跨平台洞察 + 各平台 Top1 摘要，写入 ai_summary 并标注类型。"""
    if not llm_enabled():
        return 0

    written = 0
    platform_articles: dict[str, list[dict]] = {}
    for p in platforms:
        articles = list(
            HotArticle.objects.filter(platform=p)
            .order_by('-heat_score')[:PLATFORM_TOP_N]
            .values('title', 'heat_score')
        )
        if articles:
            platform_articles[p.name] = articles

    # 跨平台洞察 → 存到「非任一平台 Top1」的最低热度文章。
    # 若存全局最低热度文章，且该文章恰好是某平台唯一一篇（=该平台 Top1），
    # 后续平台摘要会覆盖它，导致跨平台洞察丢失。
    insight = generate_cross_platform_insight(platform_articles)
    if insight:
        top1_ids = {
            i for i in (
                HotArticle.objects.filter(platform=p)
                .order_by('-heat_score').values_list('id', flat=True).first()
                for p in platforms
            ) if i
        }
        bottom = (
            HotArticle.objects.exclude(id__in=top1_ids)
            .order_by('heat_score', 'created_at').first()
            or HotArticle.objects.order_by('heat_score', 'created_at').first()
        )
        if bottom:
            bottom.ai_summary = f'[Cross] {insight}'
            bottom.ai_summary_type = 'cross'
            bottom.save(update_fields=['ai_summary', 'ai_summary_type', 'ai_analyzed_at'])
            written += 1

    # 各平台趋势 → 存到各自最热文章的 ai_summary
    for p in platforms:
        articles = list(
            HotArticle.objects.filter(platform=p)
            .order_by('-heat_score')[:PLATFORM_TOP_N]
            .values('title', 'heat_score')
        )
        if not articles:
            continue
        trend = generate_trend_summary(p.name, articles)
        if trend:
            top = HotArticle.objects.filter(platform=p).order_by('-heat_score').first()
            if top:
                top.ai_summary = f'[{p.name}] {trend}'
                top.ai_summary_type = 'platform'
                top.save(update_fields=['ai_summary', 'ai_summary_type', 'ai_analyzed_at'])
                written += 1

    return written


def analyze_all(
    platform_slug: str | None = None,
    with_llm: bool = False,
    dry_run: bool = False,
) -> dict:
    """对热点文章执行 AI 分析（关键词+情感，可选 LLM 趋势摘要）。"""
    platforms = _active_platforms(platform_slug)
    analyzed = 0

    for p in platforms:
        articles = list(
            HotArticle.objects.filter(platform=p)
            .order_by('-heat_score')[:PLATFORM_TOP_N]
        )
        if not articles:
            continue

        if dry_run:
            for a in articles:
                result = analyze_article(a.title, a.summary)
                analyzed += 1
            continue

        for a in articles:
            result = analyze_article(a.title, a.summary)
            a.ai_keywords = result['keywords'][:8]
            a.ai_sentiment = result['sentiment']
            # 文章级分析先清空旧 LLM 摘要，随后由 _generate_llm_trends 重建
            a.ai_summary = ''
            a.ai_summary_type = ''
            a.ai_analyzed_at = timezone.now()
            a.save(update_fields=[
                'ai_keywords', 'ai_sentiment', 'ai_summary',
                'ai_summary_type', 'ai_analyzed_at',
            ])
            analyzed += 1

    llm_written = 0
    if with_llm and not dry_run:
        llm_written = _generate_llm_trends(platforms)

    return {
        'analyzed': analyzed,
        'platforms': len(platforms),
        'llm_enabled': llm_enabled(),
        'llm_summaries_written': llm_written,
    }


# ---------- 一键刷新 ----------

def run_refresh() -> dict:
    """一键刷新：抓取(热榜+新闻) → 新闻漏斗（仅采集，不推送）。

    AI 关键字/情感分析已从采集链路移除（2026-08-26，待重新设计）；
    飞书推送也暂时关闭（push_report/push_news_digest 仍可手动调用）。
    """
    fetch_result = fetch_all()

    # 新闻漏斗（news 分类源 → NewsItem + 每日要闻）
    from myapp.services.news import run_news_funnel
    news_result = run_news_funnel()

    return {
        'fetch': fetch_result,
        'news': news_result,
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

    scored.sort(key=lambda d: d['score'], reverse=True)
    return scored[:top_n]
