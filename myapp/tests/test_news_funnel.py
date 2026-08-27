"""新闻采集漏斗测试（各阶段单测，mock LLM 避免真实调用）。"""
from datetime import timedelta
from unittest.mock import patch

from django.test import TestCase
from django.utils import timezone
from myapp.models import HotArticle, NewsItem, Platform
from myapp.services import news


def _item(title, url, **kw):
    base = {'title': title, 'url': url, 'content': '', 'heat_score': 0,
            'published_at': timezone.now(), 'source_name': '测试源'}
    base.update(kw)
    return base


class HardFilterTest(TestCase):
    def test_rules_filter(self):
        now = timezone.now()
        items = [
            _item('有效标题长度足够有内容', 'https://a.com/1'),
            _item('短', 'https://b.com/2'),                        # 过短
            _item('', 'https://c.com/3'),                          # 空标题
            _item('旧闻 很久以前的消息', 'https://d.com/4',
                  published_at=now - timedelta(days=10)),          # 超新鲜度窗口
            _item('的 了 在 是 我', 'https://e.com/5'),            # 纯停用词
            _item('有效标题', 'https://rebang.today/6'),           # 黑名单域名
            _item('有效标题2', ''),                                # 无 url
        ]
        out = news.hard_filter(items)
        self.assertEqual(len(out), 1)


class DedupTest(TestCase):
    def test_url_and_title_dedup(self):
        now = timezone.now()
        items = [
            _item('同一条新闻标题', 'https://a.com/1'),
            _item('同一条新闻标题', 'https://a.com/1?utm_source=x#frag'),  # URL 归一化
            _item('另一条新闻', 'https://b.com/2'),
        ]
        out = news.dedup(items)
        self.assertEqual(len(out), 2)
        self.assertEqual(out[0]['title'], '同一条新闻标题')


class BorrowHeatTest(TestCase):
    def test_borrows_heat_from_hotlist(self):
        hot_p = Platform.objects.create(name='微博', slug='weibo', color='#111',
                                        icon='1', category='hot')
        HotArticle.objects.create(platform=hot_p, title='小米 发布 新品', summary='',
                                  source_url='https://w.com/1', heat_score=5000,
                                  published_at=timezone.now())
        item = _item('小米 新品 值得期待', 'https://x.com/1')
        rows = news._load_hot_rows()
        heat = news.borrow_heat(item, rows)
        self.assertGreater(heat, 0)


class ClusterTest(TestCase):
    def test_same_event_merges(self):
        items = [
            _item('OpenAI 发布 GPT-6 大模型 引发行业震动', 'https://a.com/1'),
            _item('OpenAI GPT-6 发布 业界热议', 'https://b.com/2'),
            _item('某公司财报 净利润翻倍', 'https://c.com/3'),
        ]
        clusters = news.cluster(items)
        self.assertEqual(len(clusters), 2)   # 前两条同题合并
        merged = [c for c in clusters if c['cluster_size'] == 2]
        self.assertEqual(len(merged), 1)
        self.assertTrue(all(c['cluster_key'] for c in clusters))


class AISelectTest(TestCase):
    def test_heuristic_fallback_when_llm_off(self):
        # 两个不同主题的条目，应形成 2 个独立簇
        clusters = news.cluster([
            _item('OpenAI 发布 GPT-6 大模型', 'https://a.com/1', heat_score=500),
            _item('银行下调存款利率', 'https://b.com/2'),
        ])
        self.assertEqual(len(clusters), 2)
        with patch('myapp.services.news.llm_available', return_value=False):
            selected = news.ai_select(clusters)
        self.assertEqual(len(selected), 2)
        self.assertTrue(any(s['is_digest'] for s in selected))

    def test_llm_json_parsed(self):
        clusters = news.cluster([_item('标题一 关键词 ABC', 'https://a.com/1')])
        raw = '{"items":[{"idx":0,"importance":9,"summary":"重点","reason":"影响大"}]}'
        with patch('myapp.services.news.llm_available', return_value=True), \
             patch('myapp.services.news.invoke_sync', return_value=raw):
            selected = news.ai_select(clusters)
        self.assertEqual(len(selected), 1)
        self.assertEqual(selected[0]['importance'], 9)
        self.assertEqual(selected[0]['summary'], '重点')

    def test_parse_select_json_defensive(self):
        # 代码围栏包裹 + 畸形 JSON → 空
        self.assertEqual(news._parse_select_json('```json\n{"items":[]}\n```'), {})
        self.assertEqual(news._parse_select_json('不是 JSON'), {})
        self.assertEqual(news._parse_select_json(None), {})


class SaveNewsItemsTest(TestCase):
    def test_upsert_digest_refresh_and_prune(self):
        now = timezone.now()
        # 预置一条旧 digest + 一条超期非 digest（应被剪掉）
        NewsItem.objects.create(title='旧要闻', content='', source_url='https://old.com/1',
                                source_name='旧源', is_digest=True,
                                published_at=now - timedelta(days=1))
        NewsItem.objects.create(title='超期', content='', source_url='https://stale.com/2',
                                source_name='旧源', is_digest=False,
                                published_at=now - timedelta(days=30))
        selected = [{
            'title': '新要闻', 'url': 'https://new.com/1', 'content': '内容',
            'source_name': '新源', 'heat_score': 100, 'importance': 9,
            'summary': '摘要', 'reason': '理由', 'cluster_key': 'abc',
            'cluster_size': 2, 'published_at': now, 'is_digest': True,
        }]
        created, updated = news.save_news_items(selected)
        self.assertEqual(created, 1)
        # 旧 digest 被清掉（不再入选）
        self.assertFalse(NewsItem.objects.get(source_url='https://old.com/1').is_digest)
        # 超期非 digest 被剪掉
        self.assertFalse(NewsItem.objects.filter(source_url='https://stale.com/2').exists())
        # 幂等：再次保存 → update 不重复建
        created2, updated2 = news.save_news_items(selected)
        self.assertEqual(created2, 0)
        self.assertEqual(updated2, 1)
        self.assertEqual(NewsItem.objects.get(source_url='https://new.com/1').first_seen_at is not None, True)
