"""初始化平台配置（幂等，可重复执行）。

新库引导命令：创建平台的 name/slug/color/icon/display_type/sort_order。
数据库迁移（PostgreSQL 18）后先跑本命令，前端才有平台可展示。
"""
from django.core.management.base import BaseCommand

from myapp.models import Platform

PLATFORMS = [
    {'name': '微博', 'slug': 'weibo', 'color': '#e6162d', 'icon': '💬', 'display_type': 'ranked', 'sort_order': 1},
    {'name': '百度', 'slug': 'baidu', 'color': '#2932e1', 'icon': '🔎', 'display_type': 'ranked', 'sort_order': 2},
    {'name': '头条', 'slug': 'toutiao', 'color': '#e5433b', 'icon': '📰', 'display_type': 'ranked', 'sort_order': 3},
    {'name': '知乎', 'slug': 'zhihu', 'color': '#0084ff', 'icon': '🧠', 'display_type': 'ranked', 'sort_order': 4},
    {'name': '抖音', 'slug': 'douyin', 'color': '#e94560', 'icon': '🎵', 'display_type': 'ranked', 'sort_order': 5},
    {'name': 'B站', 'slug': 'bilibili', 'color': '#fb7299', 'icon': '📺', 'display_type': 'feed', 'sort_order': 6},
    {'name': '油管', 'slug': 'youtube', 'color': '#ff7b72', 'icon': '▶️', 'display_type': 'feed', 'sort_order': 7},
    {'name': 'RSS', 'slug': 'rss', 'color': '#ff6600', 'icon': '📡', 'display_type': 'feed', 'sort_order': 8},
    {'name': '兜底', 'slug': 'fallback', 'color': '#64748b', 'icon': '🧩', 'display_type': 'feed', 'sort_order': 9},
]


class Command(BaseCommand):
    help = '初始化平台配置（幂等，可重复执行）'

    def handle(self, *args, **options):
        created = updated = 0
        for data in PLATFORMS:
            _, was_created = Platform.objects.update_or_create(slug=data['slug'], defaults=data)
            if was_created:
                created += 1
            else:
                updated += 1
        self.stdout.write(self.style.SUCCESS(f'平台初始化完成: 新建 {created}, 更新 {updated}'))
