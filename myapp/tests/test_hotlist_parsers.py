"""热榜页解析器测试"""
from django.test import TestCase
from myapp.services.collectors.hotlist_parsers import (
    get_hotlist_parser, parse_weibo_hotlist, parse_baidu_hotlist,
)

WEIBO_MD = """# 微博热搜
1. 测试话题一  1234567
2. 测试话题二  890123
3. 无热度话题
"""
BAIDU_MD = """# 百度实时热搜
1. 百度话题一  12.5万
2. 百度话题二  3万
"""


class IterRankedRowsTest(TestCase):
    def test_weibo(self):
        items = parse_weibo_hotlist(WEIBO_MD)
        self.assertEqual(len(items), 2)          # 第3行无热度但应有标题
        self.assertEqual(items[0].title, '测试话题一')
        self.assertEqual(items[0].heat_score, 1234567)
        self.assertIn('s.weibo.com', items[0].url)

    def test_baidu_wan(self):
        items = parse_baidu_hotlist(BAIDU_MD)
        self.assertEqual(items[0].heat_score, 125000)
        self.assertIn('baidu.com', items[0].url)

    def test_parser_registry(self):
        self.assertIsNotNone(get_hotlist_parser('weibo-hot'))
        self.assertIsNone(get_hotlist_parser('no-such'))
