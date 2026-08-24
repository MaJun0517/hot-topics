"""AI 分析管理命令 — 薄包装。

分析逻辑已抽取至 `myapp.services.ingest`（文章级分析 + LLM 趋势摘要），
本命令仅作 CLI 入口。
"""
from django.core.management.base import BaseCommand

from myapp.services import ingest


class Command(BaseCommand):
    help = '对热点数据执行 AI 分析（关键词提取 / 情感分析 / 趋势摘要）'

    def add_arguments(self, parser):
        parser.add_argument(
            '--platform', type=str, default=None,
            help='指定平台 slug（不指定则分析全部）',
        )
        parser.add_argument(
            '--all', action='store_true',
            help='同时生成 LLM 趋势摘要（需配置 AI_LLM_ENABLED 与 AI_LLM_API_KEY）',
        )
        parser.add_argument(
            '--dry-run', action='store_true',
            help='预览分析结果，不写入数据库',
        )

    def handle(self, *args, **options):
        result = ingest.analyze_all(
            platform_slug=options['platform'],
            with_llm=options['all'],
            dry_run=options['dry_run'],
        )

        self.stdout.write(
            f'已分析 {result["analyzed"]} 篇文章（平台数: {result["platforms"]}）'
        )
        if options['all']:
            if result['llm_enabled']:
                self.stdout.write(
                    self.style.SUCCESS(f'LLM 趋势摘要已生成 {result["llm_summaries_written"]} 条')
                )
            else:
                self.stdout.write(
                    self.style.WARNING('LLM 未启用，请在 .env 中设置 AI_LLM_ENABLED=True 和 AI_LLM_API_KEY')
                )
        if options['dry_run']:
            self.stdout.write('[预览模式] 未写入数据库')
