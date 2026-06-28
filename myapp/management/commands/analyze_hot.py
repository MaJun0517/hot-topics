"""
AI 分析管理命令 — 对热点数据执行智能分析

用法:
  python manage.py analyze_hot                     # 分析全部平台
  python manage.py analyze_hot --platform douyin   # 分析指定平台
  python manage.py analyze_hot --all               # 含 LLM 趋势摘要
  python manage.py analyze_hot --dry-run           # 预览模式，不写入数据库
"""
from __future__ import annotations

from typing import Any
from django.utils import timezone
from django.core.management.base import BaseCommand
from myapp.models import Platform, HotArticle
from myapp.services.ai import (
    extract_keywords,
    extract_keywords_batch,
    analyze_sentiment,
    analyze_article,
    generate_trend_summary,
    generate_cross_platform_insight,
)


class Command(BaseCommand):
    help = '对热点数据执行 AI 分析（关键词提取 / 情感分析 / 趋势摘要）'

    def add_arguments(self, parser):
        parser.add_argument(
            '--platform', type=str, default=None,
            help='指定平台 slug（不指定则分析全部）',
        )
        parser.add_argument(
            '--all', action='store_true',
            help='同时生成 LLM 趋势摘要（需配置 AI_LLM_API_KEY）',
        )
        parser.add_argument(
            '--dry-run', action='store_true',
            help='预览分析结果，不写入数据库',
        )

    def handle(self, *args, **options):
        target_slug = options['platform']
        do_llm = options['all']
        dry_run = options['dry_run']

        if target_slug:
            platforms = list(Platform.objects.filter(slug=target_slug, is_active=True))
        else:
            platforms = list(Platform.objects.filter(is_active=True))

        if not platforms:
            self.stdout.write('没有可用的平台')
            return

        total = 0

        # ---- 文章级分析（jieba 关键词 + 情感）----
        for p in platforms:
            articles = list(
                HotArticle.objects
                .filter(platform=p)
                .order_by('-heat_score')[:10]
            )
            if not articles:
                self.stdout.write(f'  [{p.name}] 无文章数据')
                continue

            platform_keywords: list[str] = []
            if not dry_run:
                # 批量提取平台级关键词
                platform_keywords = extract_keywords_batch(
                    [(a.title, a.summary) for a in articles],
                    topk=10,
                )

            self.stdout.write(f'\n[{p.name}] 共 {len(articles)} 篇文章')
            self.stdout.write(f'  平台关键词: {", ".join(platform_keywords)}')

            for a in articles:
                if dry_run:
                    result = analyze_article(a.title, a.summary)
                    kw_str = ', '.join(result['keywords'])
                    self.stdout.write(
                        f'  [{result["sentiment"]}] {a.title[:40]} '
                        f'-> {kw_str}'
                    )
                else:
                    result = analyze_article(a.title, a.summary)
                    a.ai_keywords = result['keywords'][:8]
                    a.ai_sentiment = result['sentiment']
                    a.ai_summary = ''
                    a.ai_analyzed_at = timezone.now()
                    a.save(update_fields=['ai_keywords', 'ai_sentiment', 'ai_summary', 'ai_analyzed_at'])
                    total += 1

        if total:
            self.stdout.write(
                self.style.SUCCESS(f'\n完成! 已分析 {total} 篇文章')
            )

        # ---- LLM 趋势摘要 ----
        if do_llm and not dry_run:
            self.stdout.write('\n--- LLM 趋势分析 ---')
            from myapp.services.ai import LLM_ENABLED

            if not LLM_ENABLED:
                self.stdout.write('LLM 未启用，请在 .env 中设置 AI_LLM_ENABLED=True 和 AI_LLM_API_KEY')
                return

            platform_articles: dict[str, list[dict[str, Any]]] = {}
            for p in platforms:
                articles = list(
                    HotArticle.objects
                    .filter(platform=p)
                    .order_by('-heat_score')[:10]
                    .values('title', 'heat_score')
                )
                if articles:
                    platform_articles[p.name] = articles

            # 跨平台洞察 — 在平台摘要之前生成，存到最低热度文章避免被覆盖
            insight = generate_cross_platform_insight(platform_articles)
            cross_saved = False

            # 各平台趋势
            for p in platforms:
                articles = list(
                    HotArticle.objects
                    .filter(platform=p)
                    .order_by('-heat_score')[:10]
                    .values('title', 'heat_score')
                )
                if not articles:
                    continue
                trend = generate_trend_summary(p.name, articles)
                if trend:
                    self.stdout.write(f'\n[Trend] {p.name} 趋势:\n{trend}')
                    # 将趋势摘要存入该平台最热文章的 ai_summary
                    top = HotArticle.objects.filter(platform=p).order_by('-heat_score').first()
                    if top:
                        top.ai_summary = f'[{p.name}] {trend}'
                        top.save(update_fields=['ai_summary', 'ai_analyzed_at'])

            # 跨平台洞察存入最低热度文章（避免覆盖平台摘要）
            if insight and not cross_saved:
                self.stdout.write(f'\n[Cross-Platform] 跨平台洞察:\n{insight}')
                bottom = HotArticle.objects.order_by('heat_score').first()
                if bottom:
                    bottom.ai_summary = f'[Cross] {insight}'
                    bottom.save(update_fields=['ai_summary', 'ai_analyzed_at'])
        elif dry_run:
            self.stdout.write('\n[预览模式] 未写入数据库')
