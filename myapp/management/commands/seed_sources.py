"""初始化默认数据源（幂等，可重复执行）。"""
from django.core.management.base import BaseCommand

from myapp.models import Platform, Source

SOURCES = [
    # 热榜页（Crawl4AI 主 → Firecrawl 兜底）
    {'slug': 'weibo-hot', 'name': '微博热搜', 'type': Source.SourceType.HOTLIST_PAGE,
     'platform': 'weibo', 'params': {'url': 'https://s.weibo.com/top/summary'},
     'chain': ['crawl4ai', 'firecrawl'], 'order': 1},
    {'slug': 'baidu-hot', 'name': '百度热搜', 'type': Source.SourceType.HOTLIST_PAGE,
     'platform': 'baidu', 'params': {'url': 'https://top.baidu.com/board?tab=realtime'},
     'chain': ['crawl4ai', 'firecrawl'], 'order': 2},
    {'slug': 'toutiao-hot', 'name': '头条热榜', 'type': Source.SourceType.HOTLIST_PAGE,
     'platform': 'toutiao', 'params': {'url': 'https://www.toutiao.com/trending/'},
     'chain': ['crawl4ai', 'firecrawl'], 'order': 3},
    {'slug': 'zhihu-hot', 'name': '知乎热榜', 'type': Source.SourceType.HOTLIST_PAGE,
     'platform': 'zhihu', 'params': {'url': 'https://www.zhihu.com/hot'},
     'chain': ['crawl4ai', 'firecrawl'], 'order': 4},
    # Agent-Reach 扩平台
    {'slug': 'bilibili-hot', 'name': 'B站热门', 'type': Source.SourceType.AGENT_REACH,
     'platform': 'bilibili', 'params': {'platform': 'bilibili'},
     'chain': ['agent_reach'], 'order': 5},
    {'slug': 'youtube-hot', 'name': '油管热门', 'type': Source.SourceType.AGENT_REACH,
     'platform': 'youtube', 'params': {'platform': 'youtube'},
     'chain': ['agent_reach'], 'order': 6},
    # AnySearch 关键词兜底
    {'slug': 'keyword-fallback', 'name': '关键词兜底', 'type': Source.SourceType.KEYWORD_SEARCH,
     'platform': 'fallback', 'params': {'query': '今日热点'},
     'chain': ['anysearch'], 'order': 7},
]


class Command(BaseCommand):
    help = '初始化默认数据源（幂等，可重复执行；依赖 seed_platforms 先建平台）'

    def handle(self, *args, **options):
        created = updated = 0
        for data in SOURCES:
            platform = Platform.objects.filter(slug=data['platform']).first()
            if platform is None:
                self.stdout.write(self.style.WARNING(f'平台 {data["platform"]} 不存在，跳过 {data["slug"]}'))
                continue
            defaults = {
                'name': data['name'],
                'source_type': data['type'],
                'platform': platform,
                'params': data['params'],
                'backend_chain': data['chain'],
                'sort_order': data['order'],
            }
            _, was_created = Source.objects.update_or_create(slug=data['slug'], defaults=defaults)
            created += was_created
            updated += (not was_created)
        self.stdout.write(self.style.SUCCESS(f'源初始化完成: 新建 {created}, 更新 {updated}'))
