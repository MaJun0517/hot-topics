from django.test import TestCase
from django.urls import reverse
from rest_framework.test import APIClient
from rest_framework import status
from myapp.models import Platform, HotArticle, Source


class PlatformAPITest(TestCase):
    def setUp(self):
        self.client = APIClient()
        self.p1 = Platform.objects.create(
            name='抖音', slug='douyin', color='#e94560', icon='🎵', sort_order=1
        )
        self.p2 = Platform.objects.create(
            name='小红书', slug='xiaohongshu', color='#f778ba', icon='📕', sort_order=2
        )
        Platform.objects.create(
            name='禁用平台', slug='disabled', color='#000', icon='X', is_active=False
        )

    def test_list_platforms(self):
        url = reverse('platform-list')
        response = self.client.get(url)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(len(response.data['results']), 3)

    def test_list_active_platforms(self):
        url = reverse('platform-list') + '?is_active=true'
        response = self.client.get(url)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(len(response.data['results']), 2)


class ArticleAPITest(TestCase):
    def setUp(self):
        self.client = APIClient()
        self.p1 = Platform.objects.create(
            name='抖音', slug='douyin', color='#e94560', icon='🎵'
        )
        self.p2 = Platform.objects.create(
            name='油管', slug='youtube', color='#ff7b72', icon='▶️'
        )
        self.a1 = HotArticle.objects.create(
            title='抖音热点', summary='摘要1', source_url='https://x.com/1',
            platform=self.p1, heat_score=900,
            published_at='2026-06-18T10:00:00Z',
        )
        self.a2 = HotArticle.objects.create(
            title='油管热点', summary='摘要2', source_url='https://x.com/2',
            platform=self.p2, heat_score=800,
            published_at='2026-06-18T09:00:00Z',
        )

    def test_list_articles(self):
        url = reverse('article-list')
        response = self.client.get(url)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(len(response.data['results']), 2)

    def test_filter_by_platform(self):
        url = reverse('article-list') + '?platform=douyin'
        response = self.client.get(url)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(len(response.data['results']), 1)
        self.assertEqual(response.data['results'][0]['title'], '抖音热点')

    def test_search_articles(self):
        url = reverse('article-list') + '?q=油管'
        response = self.client.get(url)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(len(response.data['results']), 1)
        self.assertEqual(response.data['results'][0]['platform_name'], '油管')

    def test_article_detail(self):
        url = reverse('article-detail', kwargs={'pk': self.a1.pk})
        response = self.client.get(url)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data['title'], '抖音热点')
        self.assertIn('platform_name', response.data)


class TrendOverviewTest(TestCase):
    """趋势概览：跨平台洞察按 ai_summary_type 识别并置顶"""

    def setUp(self):
        self.client = APIClient()
        self.p = Platform.objects.create(name='抖音', slug='douyin', color='#e94560', icon='🎵')
        HotArticle.objects.create(
            title='跨平台洞察载体', summary='s', source_url='https://x.com/a',
            platform=self.p, heat_score=100, published_at='2026-06-18T10:00:00Z',
            ai_analyzed_at='2026-06-18T10:00:00Z',
            ai_summary='[Cross] 跨平台洞察', ai_summary_type='cross',
        )
        HotArticle.objects.create(
            title='平台趋势载体', summary='s', source_url='https://x.com/b',
            platform=self.p, heat_score=200, published_at='2026-06-18T10:00:00Z',
            ai_analyzed_at='2026-06-18T10:00:00Z',
            ai_summary='[抖音] 平台趋势', ai_summary_type='platform',
        )

    def test_cross_insight_pinned_to_front(self):
        url = reverse('trend-overview')
        response = self.client.get(url)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data['trend_summaries'][0], '[Cross] 跨平台洞察')
        self.assertTrue(any('平台趋势' in s for s in response.data['trend_summaries']))


class CollectionStatusTest(TestCase):
    """采集状态端点：源健康列表 + 上升话题（P3 采集状态页数据源）"""

    def setUp(self):
        self.client = APIClient()
        from django.contrib.auth.models import User
        self.user = User.objects.create_user(username='t', password='p')
        self.client.force_authenticate(user=self.user)
        self.p = Platform.objects.create(name='微博', slug='weibo', color='#111', icon='1')

    def test_collection_status_lists_sources(self):
        Source.objects.create(
            name='微博热搜', slug='weibo-hot', source_type=Source.SourceType.HOTLIST_PAGE,
            platform=self.p, backend_chain=['crawl4ai', 'firecrawl'],
            last_result={'status': 'ok', 'count': 10},
        )
        resp = self.client.get('/api/collection-status/')
        self.assertEqual(resp.status_code, 200)
        data = resp.json()
        self.assertEqual(len(data['sources']), 1)
        self.assertEqual(data['sources'][0]['slug'], 'weibo-hot')
        self.assertIn('rising_topics', data)
