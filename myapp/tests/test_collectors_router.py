"""后端路由与回退测试"""
from unittest.mock import patch

from django.test import TestCase, override_settings
from myapp.models import Platform, Source
from myapp.services.collectors import run_source
from myapp.services.collectors.base import (
    BaseBackend, CollectedItem, get_rate_limiter, reset_rate_limiters,
)


class _AlwaysItemsBackend(BaseBackend):
    name = 'always_items'
    def fetch(self, source):
        return [CollectedItem(title='a', url='https://x.com/a')]


class _AlwaysEmptyBackend(BaseBackend):
    name = 'always_empty'
    def fetch(self, source):
        return []


class _AlwaysErrorBackend(BaseBackend):
    name = 'always_error'
    def fetch(self, source):
        raise RuntimeError('backend down')


@override_settings(COLLECT_MIN_INTERVAL_SECONDS=0)  # 禁用限速 sleep，防测试变慢
class RouterTest(TestCase):
    def setUp(self):
        reset_rate_limiters()
        self.p = Platform.objects.create(name='微博', slug='weibo', color='#111', icon='1')
        # 注册表是模块级 dict，测试里直接注入探针后端
        from myapp.services import collectors
        collectors.BACKEND_REGISTRY['_always_items'] = _AlwaysItemsBackend
        collectors.BACKEND_REGISTRY['_always_empty'] = _AlwaysEmptyBackend
        collectors.BACKEND_REGISTRY['_always_error'] = _AlwaysErrorBackend
        self.addCleanup(lambda: collectors.BACKEND_REGISTRY.pop('_always_items', None))
        self.addCleanup(lambda: collectors.BACKEND_REGISTRY.pop('_always_empty', None))
        self.addCleanup(lambda: collectors.BACKEND_REGISTRY.pop('_always_error', None))

    def _source(self, chain):
        return Source.objects.create(
            name='s', slug='s', source_type=Source.SourceType.HOTLIST_PAGE,
            platform=self.p, backend_chain=chain,
        )

    def test_first_backend_wins(self):
        items, err = run_source(self._source(['_always_items']))
        self.assertEqual(len(items), 1)
        self.assertIsNone(err)

    def test_falls_back_on_empty(self):
        items, err = run_source(self._source(['_always_empty', '_always_items']))
        self.assertEqual(len(items), 1)

    def test_falls_back_on_error(self):
        items, err = run_source(self._source(['_always_error', '_always_items']))
        self.assertEqual(len(items), 1)
        self.assertIsNone(err)

    def test_all_fail_returns_error(self):
        items, err = run_source(self._source(['_always_error', '_always_empty']))
        self.assertEqual(items, [])
        self.assertIsNotNone(err)

    def test_unregistered_backend_skipped(self):
        items, err = run_source(self._source(['no_such_backend', '_always_items']))
        self.assertEqual(len(items), 1)

    def test_run_source_calls_rate_limiter(self):
        # run_source 在 fetch 前调用 get_rate_limiter().wait()
        with patch('myapp.services.collectors.get_rate_limiter') as m:
            m.return_value.wait = lambda: None
            run_source(self._source(['_always_items']))
        self.assertTrue(m.called)


class RateLimiterRegistryTest(TestCase):
    def setUp(self):
        reset_rate_limiters()

    def tearDown(self):
        reset_rate_limiters()

    def test_shared_per_backend_name(self):
        a = get_rate_limiter('crawl4ai')
        b = get_rate_limiter('crawl4ai')
        self.assertIs(a, b)

    def test_reset_clears_registry(self):
        a = get_rate_limiter('crawl4ai')
        reset_rate_limiters()
        b = get_rate_limiter('crawl4ai')
        self.assertIsNot(a, b)
