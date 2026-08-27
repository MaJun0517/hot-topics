"""AI 分析管理命令 — 手动触发完整分析并落快照。

分析逻辑在 `myapp.services.analysis.run_analysis`（四块内容：趋势解读/关键词/情感/上升话题）。
DeepSeek 未配置时趋势解读走规则兜底，命令不报错。
"""
from django.core.management.base import BaseCommand

from myapp.services import analysis


class Command(BaseCommand):
    help = '对热点数据执行 AI 分析（趋势解读/关键词/情感/上升话题）并保存快照'

    def add_arguments(self, parser):
        parser.add_argument(
            '--platform', type=str, default=None,
            help='指定平台 slug（不指定则分析全部热榜平台）',
        )
        parser.add_argument(
            '--dry-run', action='store_true',
            help='预览分析结果，不写入数据库（也不落快照）',
        )

    def handle(self, *args, **options):
        payload = analysis.run_analysis(
            platform=options['platform'],
            dry_run=options['dry_run'],
        )
        if not options['dry_run']:
            analysis.save_snapshot(payload)

        insight = payload['trend_insight']
        self.stdout.write(
            f'已分析 {payload["analyzed_count"]} 篇文章'
            f' | 关键词 {len(payload["keywords"])} 个'
            f' | 情感 {payload["sentiment"]}'
            f' | 上升话题 {len(payload["rising_topics"])} 条'
        )
        self.stdout.write(
            self.style.SUCCESS(
                f'趋势解读（{"LLM" if insight["llm"] else "规则兜底"}）: {insight["text"][:60]}…'
            )
        )
        if options['dry_run']:
            self.stdout.write('[预览模式] 未写入数据库')
