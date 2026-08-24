"""初始化默认数据源（幂等，可重复执行）。"""
from django.core.management.base import BaseCommand

from myapp.models import Platform, Source

SOURCES = [
    # 公开 JSON API（public_api 后端，配置驱动）
    {'slug': 'weibo-hot', 'name': '微博热搜', 'type': Source.SourceType.HOTLIST_PAGE,
     'platform': 'weibo',
     'params': {'url': 'https://weibo.com/ajax/side/hotSearch',
                'headers': {'Referer': 'https://weibo.com/'},  # 缺 Referer 会 403
                'item_key': 'data.realtime', 'title_key': 'word', 'heat_key': 'num',
                'url_template': 'https://s.weibo.com/weibo?q={title}'},
     'chain': ['public_api'], 'order': 1},
    {'slug': 'bilibili-hot', 'name': 'B站热门', 'type': Source.SourceType.HOTLIST_PAGE,
     'platform': 'bilibili',
     'params': {'url': 'https://api.bilibili.com/x/web-interface/ranking/v2?rid=0&type=all',
                'item_key': 'data.list', 'title_key': 'title', 'heat_key': 'stat.view',
                'url_key': 'bvid', 'url_template': 'https://www.bilibili.com/video/{id}'},
     'chain': ['public_api'], 'order': 2},
    # 热榜页（Crawl4AI 主 → Firecrawl 兜底）
    {'slug': 'baidu-hot', 'name': '百度热搜', 'type': Source.SourceType.HOTLIST_PAGE,
     'platform': 'baidu', 'params': {'url': 'https://top.baidu.com/board?tab=realtime'},
     'chain': ['crawl4ai', 'firecrawl'], 'order': 3},
    {'slug': 'toutiao-hot', 'name': '头条热榜', 'type': Source.SourceType.HOTLIST_PAGE,
     'platform': 'toutiao', 'params': {'url': 'https://www.toutiao.com/trending/'},
     'chain': ['crawl4ai', 'firecrawl'], 'order': 4},
    {'slug': 'zhihu-hot', 'name': '知乎热榜', 'type': Source.SourceType.HOTLIST_PAGE,
     'platform': 'zhihu', 'params': {'url': 'https://www.zhihu.com/hot'},
     'chain': ['crawl4ai', 'firecrawl'], 'order': 5},
    # Agent-Reach 扩平台（暂缓：1.5.0 无 read 命令，待改直连底层工具）
    {'slug': 'youtube-hot', 'name': '油管热门', 'type': Source.SourceType.AGENT_REACH,
     'platform': 'youtube', 'params': {'platform': 'youtube'},
     'chain': ['agent_reach'], 'order': 6},
    # AnySearch 关键词兜底（数据质量差，默认停用）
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
