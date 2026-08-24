"""上升话题识别测试"""
from datetime import timedelta
from django.test import TestCase
from django.utils import timezone
from myapp.models import Platform, HotArticle, HeatSnapshot
from myapp.services.ingest import detect_rising_topics


class DetectRisingTopicsTest(TestCase):
    def setUp(self):
        self.p = Platform.objects.create(name='微博', slug='weibo', color='#111', icon='1')

    def test_rising_heat_and_new_on_board(self):
        now = timezone.now()
        rising = HotArticle.objects.create(
            title='上升话题', summary='s', source_url='https://x.com/r',
            platform=self.p, heat_score=300, published_at=now, first_seen_at=now - timedelta(hours=1),
        )
        HotArticle.objects.create(
            title='稳定话题', summary='s', source_url='https://x.com/f',
            platform=self.p, heat_score=500, published_at=now, first_seen_at=now - timedelta(days=3),
        )
        HeatSnapshot.objects.create(article=rising, heat=100, captured_at=now - timedelta(hours=2))
        HeatSnapshot.objects.create(article=rising, heat=300, captured_at=now - timedelta(hours=1))
        # 稳定话题快照无增长
        HeatSnapshot.objects.create(article=HotArticle.objects.get(source_url='https://x.com/f'),
                                    heat=500, captured_at=now - timedelta(hours=2))
        HeatSnapshot.objects.create(article=HotArticle.objects.get(source_url='https://x.com/f'),
                                    heat=500, captured_at=now - timedelta(hours=1))

        result = detect_rising_topics()
        slugs = [r['title'] for r in result]
        self.assertIn('上升话题', slugs)
        self.assertNotIn('稳定话题', slugs)

    def test_growth_ratio_threshold(self):
        now = timezone.now()
        a = HotArticle.objects.create(
            title='微升', summary='s', source_url='https://x.com/m',
            platform=self.p, heat_score=120, published_at=now, first_seen_at=now - timedelta(days=1),
        )
        HeatSnapshot.objects.create(article=a, heat=100, captured_at=now - timedelta(hours=2))
        HeatSnapshot.objects.create(article=a, heat=120, captured_at=now - timedelta(hours=1))
        # 增长 0.2 < 0.5 阈值 → 不计入
        self.assertEqual(detect_rising_topics(), [])
