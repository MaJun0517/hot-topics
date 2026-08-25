from django.test import TestCase
from django.db.utils import IntegrityError
from myapp.models import Platform, HotArticle


class PlatformModelTest(TestCase):
    def test_create_platform(self):
        p = Platform.objects.create(
            name='抖音',
            slug='douyin',
            color='#e94560',
            icon='🎵',
            sort_order=1,
        )
        self.assertEqual(str(p), '抖音')
        self.assertEqual(p.slug, 'douyin')

    def test_slug_unique(self):
        Platform.objects.create(name='A', slug='test', color='#000', icon='X')
        with self.assertRaises(IntegrityError):
            Platform.objects.create(name='B', slug='test', color='#111', icon='Y')

    def test_is_active_default(self):
        p = Platform.objects.create(name='Test', slug='test2', color='#000', icon='T')
        self.assertTrue(p.is_active)


class HotArticleModelTest(TestCase):
    def setUp(self):
        self.platform = Platform.objects.create(
            name='抖音', slug='douyin', color='#e94560', icon='🎵'
        )

    def test_create_article(self):
        article = HotArticle.objects.create(
            title='测试热点标题',
            summary='这是一段测试摘要内容',
            source_url='https://example.com/article/1',
            platform=self.platform,
            heat_score=9800000,
            published_at='2026-06-18T10:00:00Z',
        )
        self.assertEqual(article.title, '测试热点标题')
        self.assertEqual(article.platform.slug, 'douyin')

    def test_ordering_by_heat_score(self):
        a1 = HotArticle.objects.create(
            title='Hot 1', summary='S1', source_url='https://x.com/1',
            platform=self.platform, heat_score=500,
            published_at='2026-06-18T10:00:00Z',
        )
        a2 = HotArticle.objects.create(
            title='Hot 2', summary='S2', source_url='https://x.com/2',
            platform=self.platform, heat_score=900,
            published_at='2026-06-18T10:00:00Z',
        )
        articles = list(HotArticle.objects.all())
        self.assertEqual(articles[0].heat_score, 900)
        self.assertEqual(articles[1].heat_score, 500)


from django.db import IntegrityError
from myapp.models import Source, HeatSnapshot


class SourceModelTest(TestCase):
    def setUp(self):
        from myapp.models import Platform
        self.p = Platform.objects.create(name='微博', slug='weibo', color='#111', icon='1')

    def test_create_hotlist_source(self):
        s = Source.objects.create(
            name='微博热搜', slug='weibo-hot',
            source_type=Source.SourceType.HOTLIST_PAGE,
            platform=self.p,
            params={'url': 'https://s.weibo.com/top/summary'},
            backend_chain=['crawl4ai', 'firecrawl'],
        )
        self.assertEqual(s.source_type, 'hotlist_page')
        self.assertEqual(s.backend_chain, ['crawl4ai', 'firecrawl'])
        self.assertTrue(s.is_active)
        self.assertEqual(s.interval_minutes, 0)


class HeatSnapshotTest(TestCase):
    def setUp(self):
        from myapp.models import Platform, HotArticle
        self.p = Platform.objects.create(name='微博', slug='weibo', color='#111', icon='1')
        self.a = HotArticle.objects.create(
            title='话题', summary='s', source_url='https://x.com/1',
            platform=self.p, heat_score=100, published_at='2026-06-18T10:00:00Z',
        )

    def test_unique_article_captured(self):
        HeatSnapshot.objects.create(article=self.a, heat=100, captured_at='2026-06-18T12:00:00Z')
        with self.assertRaises(IntegrityError):
            HeatSnapshot.objects.create(article=self.a, heat=200, captured_at='2026-06-18T12:00:00Z')

    def test_first_seen_default(self):
        self.assertIsNone(self.a.first_seen_at)


from django.contrib.auth.models import User
from myapp.models import AiApproval, AiConversation, AiMessage, AiToolRun, AiUsage

class AiModelsTest(TestCase):
    def setUp(self):
        self.u = User.objects.create_user(username='u1', password='p')
        self.c = AiConversation.objects.create(user=self.u, title='新对话')

    def test_message_and_tool_run(self):
        m = AiMessage.objects.create(conversation=self.c, role='user', content='你好')
        r = AiToolRun.objects.create(conversation=self.c, message=m, tool_name='query_hot_topics',
                                     arguments={'platform': 'weibo'}, status='success', latency_ms=12)
        self.assertEqual(AiMessage.objects.filter(conversation=self.c).count(), 1)
        self.assertEqual(AiToolRun.objects.get(pk=r.pk).tool_name, 'query_hot_topics')
        self.assertEqual(str(self.c.title), '新对话')

    def test_usage_defaults(self):
        u = AiUsage.objects.create(model='deepseek-v4-flash', input_tokens=10, output_tokens=5, total_tokens=15)
        self.assertEqual(u.cache_read_tokens, 0)

    def test_approval(self):
        a = AiApproval.objects.create(conversation=self.c, tool_name='push_feishu',
                                      arguments={'format': 'excel'}, description='推送今日速报')
        self.assertEqual(a.status, AiApproval.Status.PENDING)
        self.assertEqual(AiApproval.objects.filter(conversation=self.c).count(), 1)
