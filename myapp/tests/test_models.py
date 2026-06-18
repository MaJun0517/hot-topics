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
