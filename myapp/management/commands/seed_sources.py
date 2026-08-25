"""初始化默认数据源（幂等，可重复执行）。

采集链路（P1 后优化）：后端池 = public_api / crawl4ai / firecrawl / agent_reach / anysearch。
- anysearch 作为各平台后端链的「末级兜底」（query 按平台派生 + host_hints 过滤）。
- 抖音走 firecrawl 渲染（SPA 需 waitFor）；知乎/头条渲染被反爬挡死，仅 anysearch 兜底。
- RSS 合并为单源 `rss-feeds`（一平台一源约束：save_items 按 platform 下榜删除，
  同平台挂多源会互相删文章）。
- 每个源显式写 is_active（update_or_create 会落库；重跑 seed 会覆盖手工改的启用状态）。
"""
from django.core.management.base import BaseCommand

from myapp.models import Platform, Source

SOURCES = [
    # 公开 JSON API（public_api 后端，配置驱动）+ anysearch 末级兜底
    {'slug': 'weibo-hot', 'name': '微博热搜', 'type': Source.SourceType.HOTLIST_PAGE,
     'platform': 'weibo',
     'params': {'url': 'https://weibo.com/ajax/side/hotSearch',
                'headers': {'Referer': 'https://weibo.com/'},  # 缺 Referer 会 403
                'item_key': 'data.realtime', 'title_key': 'word', 'heat_key': 'num',
                'url_template': 'https://s.weibo.com/weibo?q={title}'},
     'chain': ['public_api', 'anysearch'], 'order': 1, 'active': True},
    {'slug': 'bilibili-hot', 'name': 'B站热门', 'type': Source.SourceType.HOTLIST_PAGE,
     'platform': 'bilibili',
     'params': {'url': 'https://api.bilibili.com/x/web-interface/ranking/v2?rid=0&type=all',
                'item_key': 'data.list', 'title_key': 'title', 'heat_key': 'stat.view',
                'url_key': 'bvid', 'url_template': 'https://www.bilibili.com/video/{id}'},
     'chain': ['public_api', 'anysearch'], 'order': 2, 'active': True},
    # 百度热榜（Crawl4AI 渲染主 → Firecrawl 云兜底 → anysearch 末级）
    {'slug': 'baidu-hot', 'name': '百度热搜', 'type': Source.SourceType.HOTLIST_PAGE,
     'platform': 'baidu', 'params': {'url': 'https://top.baidu.com/board?tab=realtime'},
     'chain': ['crawl4ai', 'firecrawl', 'anysearch'], 'order': 3, 'active': True},
    # 知乎热榜：直连/渲染均被反爬挡（firecrawl 登录墙、crawl4ai 容器 500），仅 anysearch 兜底
    {'slug': 'zhihu-hot', 'name': '知乎热榜', 'type': Source.SourceType.HOTLIST_PAGE,
     'platform': 'zhihu', 'params': {'url': 'https://www.zhihu.com/hot'},
     'chain': ['anysearch'], 'order': 4, 'active': True},
    # 头条热榜：无公开 URL（/trending 404），仅 anysearch 搜索兜底
    {'slug': 'toutiao-hot', 'name': '头条热榜', 'type': Source.SourceType.KEYWORD_SEARCH,
     'platform': 'toutiao',
     'params': {'query': '今日头条热榜', 'domain': 'social_media'},
     'chain': ['anysearch'], 'order': 5, 'active': True},
    # 抖音热榜：SPA 需 firecrawl waitFor 渲染（crawl4ai 渲染不到 XHR 数据）→ anysearch 末级
    {'slug': 'douyin-hot', 'name': '抖音热榜', 'type': Source.SourceType.HOTLIST_PAGE,
     'platform': 'douyin',
     'params': {'url': 'https://www.douyin.com/hot', 'wait_for': 8000},
     'chain': ['firecrawl', 'anysearch'], 'order': 6, 'active': True},
    # 油管：agent_reach 直连 yt-dlp（extract_flat 只取元数据）；网络受限为 best-effort
    {'slug': 'youtube-hot', 'name': '油管热门', 'type': Source.SourceType.AGENT_REACH,
     'platform': 'youtube', 'params': {'mode': 'youtube'},
     'chain': ['agent_reach'], 'order': 7, 'active': True},
    # RSS（合并单源：36kr/少数派/阮一峰/知乎 RSS，均实测可达）— 一平台一源约束
    {'slug': 'rss-feeds', 'name': 'RSS 资讯', 'type': Source.SourceType.RSS,
     'platform': 'rss',
     'params': {'urls': ['https://36kr.com/feed', 'https://sspai.com/feed',
                        'https://www.ruanyifeng.com/blog/atom.xml', 'https://www.zhihu.com/rss']},
     'chain': ['agent_reach'], 'order': 8, 'active': True},
    # AnySearch 关键词兜底（数据质量差，默认停用）
    {'slug': 'keyword-fallback', 'name': '关键词兜底', 'type': Source.SourceType.KEYWORD_SEARCH,
     'platform': 'fallback', 'params': {'query': '今日热点'},
     'chain': ['anysearch'], 'order': 9, 'active': False},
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
                'is_active': data['active'],
            }
            _, was_created = Source.objects.update_or_create(slug=data['slug'], defaults=defaults)
            created += was_created
            updated += (not was_created)
        self.stdout.write(self.style.SUCCESS(f'源初始化完成: 新建 {created}, 更新 {updated}'))
