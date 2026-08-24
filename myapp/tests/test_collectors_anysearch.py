"""AnySearch 后端测试（mock 子进程）"""
from unittest.mock import patch
from django.test import TestCase, override_settings
from myapp.models import Platform, Source
from myapp.services.collectors.anysearch import parse_anysearch_output, AnySearchBackend


class ParseAnysearchOutputTest(TestCase):
    def test_single_result(self):
        text = """## 搜索结果
### 1. 测试标题
- **URL**: https://example.com/article
- 这是摘要内容
- 更多描述 12万热度
"""
        items = parse_anysearch_output(text)
        self.assertEqual(len(items), 1)
        self.assertEqual(items[0].title, '测试标题')
        self.assertEqual(items[0].url, 'https://example.com/article')
        self.assertGreater(items[0].heat_score, 0)

    def test_no_url_skipped(self):
        items = parse_anysearch_output('### 1. 无链接标题\n- 只有摘要\n')
        self.assertEqual(len(items), 0)


@override_settings(ANYSEARCH_CLI=__file__)
class AnySearchBackendTest(TestCase):
    def setUp(self):
        self.p = Platform.objects.create(name='兜底', slug='fallback', color='#111', icon='1')

    def test_fetch_with_query(self):
        source = Source.objects.create(
            name='检索', slug='kw', source_type=Source.SourceType.KEYWORD_SEARCH,
            platform=self.p, params={'query': '今日热点'}, backend_chain=['anysearch'],
        )
        fake = type('R', (), {'returncode': 0, 'stdout': '### 1. 标题A\n- **URL**: https://x.com/a\n- 摘要\n'})
        with patch('myapp.services.collectors.anysearch.subprocess.run',
                   return_value=fake()) as m:
            items = AnySearchBackend().fetch(source)
        self.assertEqual(len(items), 1)
        self.assertEqual(items[0].title, '标题A')
        m.assert_called_once()

    def test_no_query_returns_empty(self):
        source = Source.objects.create(
            name='空', slug='empty', source_type=Source.SourceType.KEYWORD_SEARCH,
            platform=self.p, params={}, backend_chain=['anysearch'],
        )
        self.assertEqual(AnySearchBackend().fetch(source), [])
