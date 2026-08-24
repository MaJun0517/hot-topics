"""采集统一数据类与共享工具测试"""
from django.test import TestCase
from myapp.services.collectors.base import (
    CollectedItem, parse_liked_count, extract_heat_num, retry_with_backoff,
)

class CollectedItemTest(TestCase):
    def test_defaults(self):
        item = CollectedItem(title='标题', url='https://x.com/1')
        self.assertEqual(item.heat_score, 0)
        self.assertEqual(item.content, '')
        self.assertEqual(item.hot_level, 0)
        self.assertIsNone(item.published_at)

class ParseLikedCountTest(TestCase):
    def test_wan_string(self):
        self.assertEqual(parse_liked_count('4万'), 40000)

    def test_decimal_wan(self):
        self.assertEqual(parse_liked_count('3.2万'), 32000)

    def test_int_value(self):
        self.assertEqual(parse_liked_count(12345), 12345)

    def test_invalid(self):
        self.assertEqual(parse_liked_count('abc'), 0)

class ExtractHeatNumTest(TestCase):
    def test_wan(self):
        self.assertEqual(extract_heat_num('阅读量 12.5万'), 125000)

    def test_redu(self):
        self.assertEqual(extract_heat_num('52341 热度'), 52341)

    def test_none(self):
        self.assertEqual(extract_heat_num('没有数字'), 0)

class RetryWithBackoffTest(TestCase):
    def test_retries_then_raises(self):
        calls = {'n': 0}
        def boom():
            calls['n'] += 1
            raise RuntimeError('boom')
        with self.assertRaises(RuntimeError):
            retry_with_backoff(boom, attempts=3, base_delay=0)
        self.assertEqual(calls['n'], 3)

    def test_succeeds_on_second(self):
        calls = {'n': 0}
        def flaky():
            calls['n'] += 1
            if calls['n'] < 2:
                raise RuntimeError('once')
            return 'ok'
        self.assertEqual(retry_with_backoff(flaky, attempts=3, base_delay=0), 'ok')
