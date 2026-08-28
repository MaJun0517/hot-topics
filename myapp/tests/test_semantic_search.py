"""语义检索测试 — mock 嵌入层，验证 semantic_search 工具 / 端点 / 降级。

运行前提：PostgreSQL 已装 pgvector 扩展（0012 迁移建 vector 列），否则测试库建库失败。
不加载真实 torch/sentence-transformers（embed_text/model_available 全部 mock）。
"""
from contextlib import contextmanager
from unittest.mock import patch

from django.test import TestCase

from myapp.models import HotArticle, NewsItem, Platform
from myapp.services.ai_agent.tool_registry import get_tool

_DIM = 512


def _vec(first=1.0, second=0.0):
    v = [0.0] * _DIM
    v[0] = first
    if second:
        v[1] = second
    return v


@contextmanager
def _mock_embedding_layer(*, available=True, query_vec=None):
    """mock semantic 内部从 embeddings 惰性导入的函数（contextmanager，两个 patch 同时生效）。"""
    from contextlib import ExitStack
    with ExitStack() as stack:
        stack.enter_context(patch('myapp.services.embeddings.model_available', return_value=available))
        stack.enter_context(patch('myapp.services.embeddings.embed_text',
                                  return_value=query_vec or _vec(1.0)))
        yield


class SemanticSearchToolTest(TestCase):
    def setUp(self):
        self.p = Platform.objects.create(name='微博', slug='weibo', color='#111', icon='1')
        # A=热点(与查询向量一致, dist≈0)；B=资讯(正交, dist≈1)
        self.a = HotArticle.objects.create(
            title='微博热点A', summary='', source_url='https://x.com/a',
            platform=self.p, heat_score=300, published_at='2026-08-01T00:00:00Z',
            embedding=_vec(1.0), embedding_model='bge-small-zh-v1.5')
        self.b = NewsItem.objects.create(
            title='资讯B', content='', source_url='https://x.com/b', source_name='央视',
            published_at='2026-08-01T00:00:00Z', embedding=_vec(0.0, 1.0),
            embedding_model='bge-small-zh-v1.5')

    def test_all_returns_both_sorted_by_distance(self):
        with _mock_embedding_layer():
            result = get_tool('semantic_search').invoke(
                {'query': '找相似热点', 'top_n': 5, 'source': 'all'})
        self.assertEqual(result['count'], 2)
        self.assertEqual(result['items'][0]['kind'], 'hot')
        self.assertEqual(result['items'][0]['id'], self.a.id)
        self.assertLess(result['items'][0]['distance'], result['items'][1]['distance'])
        self.assertIn('last_collected_at', result)
        # item 结构含 url/平台/热度
        first = result['items'][0]
        self.assertEqual(first['url'], 'https://x.com/a')
        self.assertEqual(first['platform'], 'weibo')
        self.assertEqual(first['heat'], 300)

    def test_source_filter(self):
        with _mock_embedding_layer():
            hot = get_tool('semantic_search').invoke({'query': 'x', 'source': 'hot'})
            news = get_tool('semantic_search').invoke({'query': 'x', 'source': 'news'})
        self.assertEqual([i['kind'] for i in hot['items']], ['hot'])
        self.assertEqual([i['kind'] for i in news['items']], ['news'])

    def test_top_n_clamped(self):
        with _mock_embedding_layer():
            result = get_tool('semantic_search').invoke({'query': 'x', 'top_n': 999})
        self.assertLessEqual(result['count'], 20)

    def test_unavailable_returns_error(self):
        with _mock_embedding_layer(available=False):
            result = get_tool('semantic_search').invoke({'query': 'x'})
        self.assertIn('error', result)
        self.assertEqual(result['items'], [])
        self.assertEqual(result['count'], 0)


class EmbedPendingTest(TestCase):
    """采集链路增量嵌入钩子（embed_pending）：best-effort，模型不可用返回 None 不抛出。"""

    def test_unavailable_returns_none(self):
        from myapp.services import embeddings
        with patch('myapp.services.embeddings.model_available', return_value=False):
            self.assertIsNone(embeddings.embed_pending())

    def test_available_calls_embed_missing_with_cap(self):
        from myapp.services import embeddings
        with patch('myapp.services.embeddings.model_available', return_value=True), \
             patch('myapp.services.embeddings.embed_missing', return_value={'embedded': 3}) as m:
            result = embeddings.embed_pending()
        self.assertEqual(result['embedded'], 3)
        m.assert_called_once()
        self.assertEqual(m.call_args.kwargs.get('cap'), 200)  # settings.EMBED_BACKFILL_CAP 默认

    def test_failure_returns_error_not_raise(self):
        from myapp.services import embeddings
        with patch('myapp.services.embeddings.model_available', return_value=True), \
             patch('myapp.services.embeddings.embed_missing', side_effect=RuntimeError('boom')):
            result = embeddings.embed_pending()
        self.assertIn('error', result)  # 不抛出，采集不阻塞


class SemanticSearchEndpointTest(TestCase):
    def setUp(self):
        self.p = Platform.objects.create(name='微博', slug='weibo', color='#111', icon='1')
        HotArticle.objects.create(
            title='热点A', summary='', source_url='https://x.com/a',
            platform=self.p, heat_score=300, published_at='2026-08-01T00:00:00Z',
            embedding=_vec(1.0), embedding_model='bge-small-zh-v1.5')

    def test_endpoint_ok(self):
        with _mock_embedding_layer():
            r = self.client.get('/api/search/semantic/?q=找X&top_n=5')
        self.assertEqual(r.status_code, 200)
        d = r.json()
        self.assertTrue(d['available'])
        self.assertEqual(d['items'][0]['title'], '热点A')

    def test_endpoint_unavailable(self):
        with _mock_embedding_layer(available=False):
            r = self.client.get('/api/search/semantic/?q=找X')
        self.assertEqual(r.status_code, 200)  # 降级返回 200 + available:False，前端好处理
        self.assertFalse(r.json()['available'])
        self.assertEqual(r.json()['items'], [])
