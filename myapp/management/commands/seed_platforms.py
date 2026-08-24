"""初始化平台配置（幂等，可重复执行）。

新库引导命令：创建 6 个平台的 name/slug/color/icon/display_type/sort_order。
数据库迁移（PostgreSQL 18）后先跑本命令，前端才有平台可展示。
"""
from django.core.management.base import BaseCommand

from myapp.models import Platform

PLATFORMS = [
    {'name': '抖音', 'slug': 'douyin', 'color': '#e94560', 'icon': '🎵', 'display_type': 'ranked', 'sort_order': 1},
    {'name': '头条', 'slug': 'toutiao', 'color': '#e5433b', 'icon': '📰', 'display_type': 'feed', 'sort_order': 2},
    {'name': '微博', 'slug': 'weibo', 'color': '#e6162d', 'icon': '💬', 'display_type': 'ranked', 'sort_order': 3},
    {'name': '小红书', 'slug': 'xiaohongshu', 'color': '#f778ba', 'icon': '📕', 'display_type': 'feed', 'sort_order': 4},
    {'name': '央视新闻', 'slug': 'cctv', 'color': '#c41230', 'icon': '📺', 'display_type': 'feed', 'sort_order': 5},
    {'name': '油管', 'slug': 'youtube', 'color': '#ff7b72', 'icon': '▶️', 'display_type': 'feed', 'sort_order': 6},
]


class Command(BaseCommand):
    help = '初始化 6 个平台的配置（幂等，可重复执行）'

    def handle(self, *args, **options):
        created = updated = 0
        for data in PLATFORMS:
            _, was_created = Platform.objects.update_or_create(slug=data['slug'], defaults=data)
            if was_created:
                created += 1
            else:
                updated += 1
        self.stdout.write(self.style.SUCCESS(f'平台初始化完成: 新建 {created}, 更新 {updated}'))
