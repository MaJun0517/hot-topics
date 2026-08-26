"""初始化默认数据源（幂等，可重复执行）。

采集链路：后端池 = public_api / crawl4ai / firecrawl / agent_reach / anysearch / rsshub / playwright。
- HOT 模块源（写 HotArticle）：微博/B站 public_api、百度 crawl4ai 链、抖音 playwright intercept（crawl4ai 渲染兜底）。
  firecrawl 已从热榜链移除（2026-08 欠费）；已移除弱源：知乎/头条（反爬/无公开 URL，仅 anysearch 兜底质量差）、油管（被墙）。
- NEWS 模块源（写 NewsItem）：rss-36kr/rss-sspai/rss-ruanyifeng/rss-zhihu，news_ingest 跨源汇总去重。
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
    # 百度热榜（Crawl4AI 渲染主 → anysearch 末级；firecrawl 已移除——2026-08 欠费）
    {'slug': 'baidu-hot', 'name': '百度热搜', 'type': Source.SourceType.HOTLIST_PAGE,
     'platform': 'baidu', 'params': {'url': 'https://top.baidu.com/board?tab=realtime'},
     'chain': ['crawl4ai', 'anysearch'], 'order': 3, 'active': True},
    # 抖音热榜：SPA，XHR 驱动。Playwright intercept 截获热榜接口 JSON（页面自带签名，绕过反爬）。
    # 实测（2026-08-26）：接口字段已从 hot_board_list 改为 word_list（51 条真实热榜）；
    # 代理（梯子）开着时抖音对境外 IP 弹「下载 APP」插屏、热榜 XHR 不发起 → 采集时不要挂代理。
    # 不强制登录会话（本机实测无需）；如日后被要求登录，可给 params 加 storage_state 并跑
    #   manage.py login_session douyin-hot。
    # Playwright 失败时 crawl4ai 渲染兜底（wait_for=8000 等 XHR 进 DOM，markdown 结构已适配）；
    # 不用 firecrawl（2026-08 欠费）/ anysearch（返回非抖音数据站链接，是垃圾）。
    {'slug': 'douyin-hot', 'name': '抖音热榜', 'type': Source.SourceType.HOTLIST_PAGE,
     'platform': 'douyin',
     'params': {'url': 'https://www.douyin.com/hot', 'mode': 'intercept',
                'intercept_url_pattern': r'hot/search/list',
                'item_key': 'data.word_list', 'title_key': 'word',
                'heat_key': 'hot_value',
                'url_template': 'https://www.douyin.com/search/{title}',
                'pinned_key': 'word_type', 'pinned_value': 14,  # 置顶 banner（无热度，置顶展示）
                'wait_for': 8000},
     'chain': ['playwright', 'crawl4ai'], 'order': 4, 'active': True},
    # ---- 官方权威新闻（official）— RSSHub 路由实测可用，无公开直连 feed → 仅 rsshub ----
    {'slug': 'rss-cctv', 'name': '央视新闻', 'type': Source.SourceType.RSS,
     'platform': 'rss', 'news_category': 'official',
     'params': {'routes': ['/cctv/news']},
     'chain': ['rsshub'], 'order': 5, 'active': True},
    {'slug': 'rss-ifeng', 'name': '凤凰网', 'type': Source.SourceType.RSS,
     'platform': 'rss', 'news_category': 'official',
     'params': {'routes': ['/ifeng/news']},
     'chain': ['rsshub'], 'order': 6, 'active': True},
    {'slug': 'rss-zaobao', 'name': '联合早报', 'type': Source.SourceType.RSS,
     'platform': 'rss', 'news_category': 'official',
     'params': {'routes': ['/zaobao/realtime']},
     'chain': ['rsshub'], 'order': 7, 'active': True},
    {'slug': 'rss-caixin', 'name': '财新', 'type': Source.SourceType.RSS,
     'platform': 'rss', 'news_category': 'official',
     'params': {'routes': ['/caixin/latest']},
     'chain': ['rsshub'], 'order': 8, 'active': True},
]

# 已移除/已拆分的旧源（seed 只 upsert 不删除，需显式停用；平台已删的源天然被跳过）
# 科技板块整体移除（2026-08-26：与抖音热榜覆盖重叠，新闻只保留官方权威）
_DEPRECATED_SOURCE_SLUGS = ['rss-feeds', 'zhihu-hot', 'toutiao-hot', 'youtube-hot',
                            'keyword-fallback', 'rss-github-ai', 'rss-cohere',
                            'rss-36kr', 'rss-zhihu',
                            'rss-ithome', 'rss-sspai', 'rss-ruanyifeng', 'rss-infoq',
                            'rss-openai', 'rss-deepseek', 'rss-anthropic', 'rss-deepmind',
                            'rss-github-deepseek', 'rss-github-openai', 'rss-github-anthropic']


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
                'news_category': data.get('news_category', 'tech'),
                'params': data['params'],
                'backend_chain': data['chain'],
                'sort_order': data['order'],
                'is_active': data['active'],
            }
            _, was_created = Source.objects.update_or_create(slug=data['slug'], defaults=defaults)
            created += was_created
            updated += (not was_created)
        # 停用已被替代的旧源（合并单源拆分为按站点源）
        deprecated = Source.objects.filter(slug__in=_DEPRECATED_SOURCE_SLUGS).update(is_active=False)
        self.stdout.write(self.style.SUCCESS(f'源初始化完成: 新建 {created}, 更新 {updated}, 停用旧源 {deprecated}'))
