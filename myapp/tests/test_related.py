from django.test import TestCase
from django.utils import timezone
from rest_framework.test import APIClient

from myapp.models import Platform, HotArticle


class RelatedEndpointTests(TestCase):
    def setUp(self):
        self.client = APIClient()
        now = timezone.now()
        self.p1 = Platform.objects.create(name='P1', slug='p1', category='hot',
                                          color='#111111', icon='P', display_type='ranked',
                                          sort_order=1, is_active=True)
        self.p2 = Platform.objects.create(name='P2', slug='p2', category='hot',
                                          color='#222222', icon='P', display_type='ranked',
                                          sort_order=2, is_active=True)
        self.base = HotArticle.objects.create(
            title='跨平台事件热度持续攀升', summary='s', source_url='http://a.example/1',
            platform=self.p1, heat_score=100, published_at=now, ai_keywords=['事件', '热搜'],
            created_at=now)
        self.rel = HotArticle.objects.create(
            title='跨平台事件官方最新回应', summary='s', source_url='http://a.example/2',
            platform=self.p1, heat_score=90, published_at=now, ai_keywords=['事件', '回应'],
            created_at=now)
        self.other = HotArticle.objects.create(
            title='某款芯片发布', summary='s', source_url='http://a.example/3',
            platform=self.p2, heat_score=50, published_at=now, ai_keywords=['芯片'],
            created_at=now)

    def test_related_excludes_self_and_orders_by_overlap(self):
        resp = self.client.get(f'/api/articles/{self.base.id}/related/')
        self.assertEqual(resp.status_code, 200)
        ids = [r['id'] for r in resp.data['results']]
        self.assertNotIn(self.base.id, ids)
        self.assertIn(self.rel.id, ids)
        self.assertNotIn(self.other.id, ids)
        self.assertEqual(ids[0], self.rel.id)

    def test_related_falls_back_to_same_platform_when_no_overlap(self):
        base = HotArticle.objects.create(
            title='冷门冷门独家', summary='s', source_url='http://a.example/4',
            platform=self.p2, heat_score=10, published_at=timezone.now(), ai_keywords=['独家'],
            created_at=timezone.now())
        resp = self.client.get(f'/api/articles/{base.id}/related/')
        self.assertEqual(resp.status_code, 200)
        ids = [r['id'] for r in resp.data['results']]
        self.assertNotIn(base.id, ids)
        self.assertTrue(all(
            HotArticle.objects.get(id=i).platform_id == base.platform_id for i in ids))
