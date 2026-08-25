"""AnySearch 后端测试（mock 子进程；覆盖派生 query / host 过滤 / 垃圾剔除）。"""
from unittest.mock import patch

from django.test import TestCase, override_settings
from myapp.models import Platform, Source
from myapp.services.collectors.anysearch import (
    _PLATFORM_FALLBACK, _derive_query, parse_anysearch_output,
    AnySearchBackend, anysearch_fallback,
)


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
        self.dy = Platform.objects.create(name='抖音', slug='douyin', color='#111', icon='1')

    def _source(self, platform, slug, params):
        return Source.objects.create(
            name=slug, slug=slug, source_type=Source.SourceType.KEYWORD_SEARCH,
            platform=platform, params=params, backend_chain=['anysearch'],
        )

    def test_fetch_with_query(self):
        source = self._source(self.p, 'kw', {'query': '今日热点'})
        fake = type('R', (), {'returncode': 0,
                              'stdout': '### 1. 标题A\n- **URL**: https://x.com/a\n- 摘要\n'})
        with patch('myapp.services.collectors.anysearch.subprocess.run',
                   return_value=fake()) as m:
            items = AnySearchBackend().fetch(source)
        self.assertEqual(len(items), 1)
        self.assertEqual(items[0].title, '标题A')
        m.assert_called_once()

    def test_fetch_derives_query_when_no_query_param(self):
        # 无 query 参数 → 按平台派生（抖音 → '抖音热榜'，domain=social_media）
        source = self._source(self.dy, 'douyin-hot', {})
        fake = type('R', (), {'returncode': 0,
                              'stdout': '### 1. 热点视频内容\n- **URL**: https://www.douyin.com/video/1\n'})
        with patch('myapp.services.collectors.anysearch.subprocess.run',
                   return_value=fake()) as m:
            items = AnySearchBackend().fetch(source)
        self.assertEqual(len(items), 1)
        cmd = m.call_args[0][0]
        self.assertIn('抖音热榜', cmd)
        self.assertIn('--domain', cmd)
        self.assertIn('social_media', cmd)

    def test_junk_and_banned_filtered(self):
        # 垃圾（根路径/短标题/==query）+ 聚合站域名 → 全部剔除
        stdout = (
            '### 1. 首页\n- **URL**: https://www.zhihu.com/\n'
            '### 2. 热榜\n- **URL**: https://www.zhihu.com/topic/1\n'
            '### 3. 知乎热榜\n- **URL**: https://www.zhihu.com/hot\n'
            '### 4. 好文章\n- **URL**: https://www.zhihu.com/question/9\n'
            '### 5. 聚合站\n- **URL**: https://rebang.today/?tab=zhihu\n'
        )
        with patch('myapp.services.collectors.anysearch.subprocess.run',
                   return_value=type('R', (), {'returncode': 0, 'stdout': stdout})()):
            items = anysearch_fallback('知乎热榜', domain='social_media',
                                       host_hints=['zhihu.com'], max_results=6)
        # 剔除 1/2(垃圾)、3(标题==query)、5(聚合站) → 只剩 4
        self.assertEqual(len(items), 1)
        self.assertEqual(items[0].url, 'https://www.zhihu.com/question/9')

    def test_host_hints_priority(self):
        # 命中 hint 的条目优先；无命中才回退全量
        stdout = (
            '### 1. 外部文章\n- **URL**: https://example.com/a\n'
            '### 2. 抖音视频\n- **URL**: https://www.douyin.com/video/1\n'
        )
        with patch('myapp.services.collectors.anysearch.subprocess.run',
                   return_value=type('R', (), {'returncode': 0, 'stdout': stdout})()):
            items = anysearch_fallback('抖音热榜', domain='social_media',
                                       host_hints=['douyin.com'])
        self.assertEqual(len(items), 1)
        self.assertEqual(items[0].url, 'https://www.douyin.com/video/1')


class DeriveQueryTest(TestCase):
    def test_fallback_mapping(self):
        self.assertEqual(_PLATFORM_FALLBACK['douyin'], ('抖音热榜', 'social_media'))
        self.assertEqual(_PLATFORM_FALLBACK['toutiao'], ('今日头条热榜', 'social_media'))

    def test_derive_query_known_platform(self):
        p = Platform.objects.create(name='抖音', slug='douyin', color='#111', icon='1')
        src = Source.objects.create(name='d', slug='douyin-hot',
                                    source_type=Source.SourceType.HOTLIST_PAGE,
                                    platform=p, params={})
        query, domain, sub = _derive_query(src)
        self.assertEqual(query, '抖音热榜')
        self.assertEqual(domain, 'social_media')
        self.assertEqual(sub, '')

    def test_derive_query_unknown_platform(self):
        p = Platform.objects.create(name='奇怪', slug='strange', color='#111', icon='1')
        src = Source.objects.create(name='s', slug='s-hot',
                                    source_type=Source.SourceType.HOTLIST_PAGE,
                                    platform=p, params={})
        query, domain, sub = _derive_query(src)
        self.assertEqual(query, '奇怪 热榜')
        self.assertEqual(domain, 'general')
        self.assertEqual(sub, '')
