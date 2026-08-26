"""初始化平台配置（幂等，可重复执行）。

新库引导命令：创建平台的 name/slug/color/icon/display_type/sort_order。
数据库迁移（PostgreSQL 18）后先跑本命令，前端才有平台可展示。
"""
from django.core.management.base import BaseCommand

from myapp.models import Platform

PLATFORMS = [
    # HOT 模块（顶栏标签 + 首页热榜网格），sort_order 唯一
    # 已移除弱源/无源/垃圾平台：头条(anysearch 兜底)、知乎(反爬)、小红书/央视(无源)、
    # 油管(被墙)、兜底(旧关键词源垃圾)
    {'name': '微博', 'slug': 'weibo', 'color': '#e6162d', 'icon': '💬', 'display_type': 'ranked', 'category': 'hot', 'sort_order': 1},
    {'name': '百度', 'slug': 'baidu', 'color': '#2932e1', 'icon': '🔎', 'display_type': 'ranked', 'category': 'hot', 'sort_order': 2},
    {'name': '抖音', 'slug': 'douyin', 'color': '#e94560', 'icon': '🎵', 'display_type': 'ranked', 'category': 'hot', 'sort_order': 3},
    {'name': 'B站', 'slug': 'bilibili', 'color': '#fb7299', 'icon': '📺', 'display_type': 'feed', 'category': 'hot', 'sort_order': 4},
    # NEWS 模块（归入 /news 要闻页，不出现在热榜网格）
    {'name': 'RSS', 'slug': 'rss', 'color': '#ff6600', 'icon': '📡', 'display_type': 'feed', 'category': 'news', 'sort_order': 5},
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
