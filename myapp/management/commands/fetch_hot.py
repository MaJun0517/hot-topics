"""从各数据源拉取热点数据 — 薄包装。

抓取逻辑已抽取至 `myapp.services.collectors`（采集后端）与
`myapp.services.ingest`（编排），本命令仅作 CLI 入口。
"""
from django.core.management.base import BaseCommand

from myapp.services import ingest


class Command(BaseCommand):
    help = '从各数据源拉取热点数据（并发执行，约 3-5 秒完成）'

    def add_arguments(self, parser):
        parser.add_argument(
            '--source', type=str, default=None,
            help='指定源 slug（不指定则采集全部）',
        )

    def handle(self, *args, **options):
        result = ingest.fetch_all(options['source'])

        self.stdout.write(
            f'源数: {result["platforms"]} | '
            f'新增: {result["created"]} | 更新: {result["updated"]}'
        )
        if result['failed']:
            self.stdout.write(self.style.WARNING(f'失败源: {", ".join(result["failed"])}'))
        if result['skipped']:
            self.stdout.write(self.style.WARNING(f'未获取到数据: {", ".join(result["skipped"])}'))
        self.stdout.write(self.style.SUCCESS('完成!'))
