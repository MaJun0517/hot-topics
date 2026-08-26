"""清理旧热点管理命令。

删除超过保留窗口（默认 7 天）未被刷新的热点文章。
- 判定依据 `updated_at`（最后一次刷新/采集时间），对当前榜单文章不受影响（每次 fetch 会刷新）。
- HeatSnapshot 随文章级联删除（FK on_delete=CASCADE）。
- 幂等可重复运行；`--dry-run` 只预览数量。
"""
from datetime import timedelta

from django.core.management.base import BaseCommand
from django.utils import timezone

from myapp.models import HotArticle


class Command(BaseCommand):
    help = '清理旧热点（超过保留窗口未刷新的文章删除，HeatSnapshot 级联清理）'

    def add_arguments(self, parser):
        parser.add_argument(
            '--days', type=int, default=7,
            help='保留窗口（天）：超过该天数未刷新的热点文章将被删除（默认 7）',
        )
        parser.add_argument(
            '--dry-run', action='store_true',
            help='仅预览将删除的数量，不实际删除',
        )

    def handle(self, *args, **options):
        days = options['days']
        cutoff = timezone.now() - timedelta(days=days)
        qs = HotArticle.objects.filter(updated_at__lt=cutoff)
        count = qs.count()

        if options['dry_run']:
            self.stdout.write(f'[预览] 将删除 {count} 条超过 {days} 天未刷新的热点文章')
            return

        ids = list(qs.values_list('id', flat=True))
        HotArticle.objects.filter(id__in=ids).delete()

        self.stdout.write(self.style.SUCCESS(
            f'已清理 {len(ids)} 条旧热点（保留窗口 {days} 天，HeatSnapshot 已级联清理）'
        ))
