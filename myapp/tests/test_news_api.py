"""新闻 API 测试。"""
from django.test import TestCase, override_settings
from django.utils import timezone
from myapp.models import NewsItem


@override_settings(ALLOWED_HOSTS=['testserver', 'localhost'])
class NewsApiTest(TestCase):
    def setUp(self):
        now = timezone.now()
        NewsItem.objects.create(title='要闻A', content='', source_url='https://a.com/1',
                                source_name='36氪', ai_importance=9, is_digest=True,
                                published_at=now)
        NewsItem.objects.create(title='普通B', content='', source_url='https://b.com/2',
                                source_name='少数派', ai_importance=2, is_digest=False,
                                published_at=now)

    def test_digest_endpoint(self):
        r = self.client.get('/api/news/digest/')
        self.assertEqual(r.status_code, 200)
        data = r.json()
        # 分组结构：official / tech 两个区块（要闻A 默认 tech 分类）
        self.assertIn('official', data)
        self.assertIn('tech', data)
        self.assertEqual(len(data['tech']), 1)
        self.assertEqual(data['tech'][0]['title'], '要闻A')
        self.assertIn('source_name', data['tech'][0])
        self.assertIn('ai_importance', data['tech'][0])

    def test_list_and_filters(self):
        r = self.client.get('/api/news/')
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r.json()['count'], 2)

        r = self.client.get('/api/news/?digest=true')
        self.assertEqual(r.json()['count'], 1)
        self.assertEqual(r.json()['results'][0]['title'], '要闻A')

        r = self.client.get('/api/news/?source=36氪')
        self.assertEqual(r.json()['count'], 1)

        r = self.client.get('/api/news/?q=普通')
        self.assertEqual(r.json()['count'], 1)

        # 分类过滤
        r = self.client.get('/api/news/?category=tech')
        self.assertEqual(r.json()['count'], 2)
        r = self.client.get('/api/news/?category=official')
        self.assertEqual(r.json()['count'], 0)

    def test_sources_endpoint(self):
        r = self.client.get('/api/news/sources/')
        self.assertEqual(r.status_code, 200)
        rows = r.json()
        self.assertEqual(len(rows), 2)
        by_name = {row['source_name']: row['cnt'] for row in rows}
        self.assertEqual(by_name['36氪'], 1)

    def test_detail_endpoint(self):
        item = NewsItem.objects.get(source_url='https://a.com/1')
        r = self.client.get(f'/api/news/{item.id}/')
        self.assertEqual(r.status_code, 200)
        self.assertIn('content', r.json())

    def test_platforms_include_category(self):
        from myapp.models import Platform
        Platform.objects.create(name='微博', slug='weibo', color='#111', icon='1', category='hot')
        Platform.objects.create(name='RSS', slug='rss', color='#111', icon='1', category='news')
        r = self.client.get('/api/platforms/')
        slugs = {p['slug']: p.get('category') for p in r.json()['results']}
        self.assertEqual(slugs.get('rss'), 'news')
        self.assertEqual(slugs.get('weibo'), 'hot')
