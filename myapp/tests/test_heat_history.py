from datetime import timedelta

from django.test import TestCase
from django.utils import timezone
from rest_framework.test import APIClient

from myapp.models import Platform, HotArticle, HeatSnapshot


class HeatHistoryTests(TestCase):
    def setUp(self):
        self.client = APIClient()
        self.p = Platform.objects.create(name='T', slug='t', category='hot',
                                         color='#000000', icon='T', display_type='ranked',
                                         sort_order=1, is_active=True)
        self.a = HotArticle.objects.create(title='x', summary='s', source_url='http://a.example/x',
                                           platform=self.p, heat_score=0, published_at=timezone.now())

    def test_aggregates_by_day_and_platform(self):
        now = timezone.now()
        HeatSnapshot.objects.create(article=self.a, heat=100, captured_at=now)
        HeatSnapshot.objects.create(article=self.a, heat=120,
                                    captured_at=now - timedelta(days=1))
        resp = self.client.get('/api/heat-history/?days=7')
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(resp.data['days'], 7)
        points = resp.data['points']
        self.assertEqual(len(points), 2)
        newest = points[-1]
        self.assertEqual(newest['count'], 1)
        self.assertEqual(newest['total_heat'], 100)
        self.assertEqual(newest['platforms'].get('t'), 100)

    def test_days_clamped_to_30(self):
        resp = self.client.get('/api/heat-history/?days=999')
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(resp.data['days'], 30)
