"""编排层入库逻辑测试（upsert + 下榜删除，保留 id 与 AI 分析）"""
from django.test import TestCase
from myapp.models import HeatSnapshot, Platform, HotArticle
from myapp.services.collectors.base import CollectedItem, fetch_og_image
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


class CrossInsightPlacementTest(TestCase):
    """跨平台洞察落点：不能选在任一平台 Top1 上（否则被平台摘要覆盖）"""

    def setUp(self):
        self.p1 = Platform.objects.create(name='单篇平台', slug='single', color='#111', icon='1')
        self.p2 = Platform.objects.create(name='多篇平台', slug='multi', color='#222', icon='2')

    def test_cross_not_on_platform_top1(self):
        # p1 只有一篇（既是它的 Top1，也是全局最低热度）→ 不能选它
        only = HotArticle.objects.create(
            title='单篇', summary='s', source_url='https://x.com/only',
            platform=self.p1, heat_score=1, published_at='2026-06-18T10:00:00Z',
        )
        HotArticle.objects.create(
            title='高热度', summary='s', source_url='https://x.com/hot',
            platform=self.p2, heat_score=999, published_at='2026-06-18T10:00:00Z',
        )
        HotArticle.objects.create(
            title='中热度', summary='s', source_url='https://x.com/mid',
            platform=self.p2, heat_score=500, published_at='2026-06-18T10:00:00Z',
        )
        # 跨平台洞察应落在 p2 的最低（'中热度'，非 p2 Top1），而不是 p1 的唯一一篇
        from unittest.mock import patch
        with patch('myapp.services.ingest.generate_cross_platform_insight',
                   return_value='跨平台观察'), \
             patch('myapp.services.ingest.generate_trend_summary',
                   return_value='平台趋势'):
            written = ingest._generate_llm_trends([self.p1, self.p2])
        # 1 条跨平台洞察 + 2 条平台摘要
        self.assertEqual(written, 3)
        cross = HotArticle.objects.get(ai_summary_type='cross')
        self.assertNotEqual(cross.pk, only.pk)          # 不能落在 p1 唯一一篇（它也是 Top1）
        self.assertEqual(cross.title, '中热度')
        # p1 的唯一一篇应是平台摘要载体，而非跨平台洞察载体
        only.refresh_from_db()
        self.assertEqual(only.ai_summary_type, 'platform')


class OgImageTests(TestCase):
    def setUp(self):
        self.plat = Platform.objects.create(
            name='测试', slug='testplat', category='hot', color='#000000',
            icon='T', display_type='ranked', sort_order=1, is_active=True,
        )

    def test_save_items_persists_item_cover_image(self):
        item = CollectedItem(title='x', url='http://a.example/1',
                             heat_score=1, content='c', cover_image='http://a.example/img.jpg')
        ingest.save_items([item], self.plat)
        art = HotArticle.objects.get(source_url='http://a.example/1')
        self.assertEqual(art.cover_image, 'http://a.example/img.jpg')

    def test_fetch_og_image_returns_none_on_failure(self):
        self.assertIsNone(fetch_og_image('http://127.0.0.1:9/nope'))
