"""从各平台官方数据源拉取热点数据 — 薄包装。

抓取逻辑已抽取至 `myapp.services.scrapers`（采集器）与
`myapp.services.ingest`（编排），本命令仅作 CLI 入口。
"""
from django.core.management.base import BaseCommand

from myapp.services import ingest


class Command(BaseCommand):
    help = '从各平台官方数据源拉取热点数据（并发执行，约 3-5 秒完成）'

    def add_arguments(self, parser):
        parser.add_argument(
            '--platform', type=str, default=None,
            help='指定平台 slug（不指定则拉取全部）',
        )

    def handle(self, *args, **options):
        result = ingest.fetch_all(options['platform'])

        self.stdout.write(
            f'平台数: {result["platforms"]} | '
            f'新增: {result["created"]} | 更新: {result["updated"]}'
        )
        if result['failed']:
            self.stdout.write(self.style.WARNING(f'失败平台: {", ".join(result["failed"])}'))
        if result['skipped']:
            self.stdout.write(self.style.WARNING(f'未获取到数据: {", ".join(result["skipped"])}'))
        self.stdout.write(self.style.SUCCESS('完成!'))
