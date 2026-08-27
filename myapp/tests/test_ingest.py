"""编排层入库逻辑测试（upsert + 下榜删除，保留 id 与 AI 分析）"""
from django.test import TestCase
from myapp.models import HeatSnapshot, Platform, HotArticle
from myapp.services.collectors.base import CollectedItem
from myapp.services import ingest


class SaveItemsTest(TestCase):
    def setUp(self):
        self.p = Platform.objects.create(
            name='抖音', slug='douyin', color='#e94560', icon='🎵'
        )

    def _items(self, urls_scores, **kw):
        return [
            CollectedItem(title=f'热点{i}', url=u, heat_score=s, **kw)
            for i, (u, s) in enumerate(urls_scores)
        ]

    def test_first_save_creates(self):
        created, updated = ingest.save_items(
            self._items([('https://x.com/1', 100), ('https://x.com/2', 200)]), self.p
        )
        self.assertEqual((created, updated), (2, 0))
        self.assertEqual(HotArticle.objects.filter(platform=self.p).count(), 2)

    def test_upsert_preserves_id_and_ai_fields(self):
        ingest.save_items(self._items([('https://x.com/1', 100), ('https://x.com/2', 200)]), self.p)
        a1 = HotArticle.objects.get(source_url='https://x.com/1')
        a1_id = a1.pk
        a1.ai_keywords = ['测试']
        a1.ai_sentiment = 'positive'
        a1.save()

        created, updated = ingest.save_items(
            self._items([('https://x.com/1', 300)]), self.p
        )
        self.assertEqual((created, updated), (0, 1))
        a1.refresh_from_db()
        self.assertEqual(a1.pk, a1_id)          # id 保留
        self.assertEqual(a1.heat_score, 300)    # 热度已更新
        self.assertEqual(a1.ai_keywords, ['测试'])   # AI 分析未被清空
        self.assertEqual(a1.ai_sentiment, 'positive')

    def test_off_board_articles_deleted(self):
        ingest.save_items(
            self._items([('https://x.com/1', 100), ('https://x.com/2', 200)]), self.p
        )
        ingest.save_items(self._items([('https://x.com/1', 100)]), self.p)
        self.assertTrue(HotArticle.objects.filter(source_url='https://x.com/1').exists())
        self.assertFalse(HotArticle.objects.filter(source_url='https://x.com/2').exists())

    def test_hot_level_persisted(self):
        ingest.save_items(
            [CollectedItem(title='爆款', url='https://x.com/b', heat_score=500, hot_level=5)],
            self.p,
        )
        a = HotArticle.objects.get(source_url='https://x.com/b')
        self.assertEqual(a.hot_level, 5)

    def test_duplicate_url_within_batch_skipped(self):
        ingest.save_items(
            self._items([('https://x.com/dup', 100), ('https://x.com/dup', 999)]), self.p
        )
        self.assertEqual(HotArticle.objects.filter(source_url='https://x.com/dup').count(), 1)

    def test_first_seen_and_heat_snapshot_recorded(self):
        created, _ = ingest.save_items(
            self._items([('https://x.com/snap', 100)]), self.p
        )
        self.assertEqual(created, 1)
        a = HotArticle.objects.get(source_url='https://x.com/snap')
        self.assertIsNotNone(a.first_seen_at)
        snap = HeatSnapshot.objects.filter(article=a).first()
        self.assertIsNotNone(snap)
        self.assertEqual(snap.heat, 100)

    def test_heat_snapshot_idempotent_same_round(self):
        ingest.save_items(self._items([('https://x.com/s1', 100)]), self.p)
        ingest.save_items(self._items([('https://x.com/s1', 100)]), self.p)
        a = HotArticle.objects.get(source_url='https://x.com/s1')
        # 两轮刷新 captured_at 不同 → 两条快照
        self.assertEqual(HeatSnapshot.objects.filter(article=a).count(), 2)

    def test_content_maps_to_summary(self):
        ingest.save_items(
            [CollectedItem(title='标题', url='https://x.com/c', content='正文内容')],
            self.p,
        )
        a = HotArticle.objects.get(source_url='https://x.com/c')
        self.assertEqual(a.summary, '正文内容')


