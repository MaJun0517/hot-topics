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
BAIDU_MD = """# 百度热搜
[ 1  ![](https://fyb-2.cdn.bcebos.com/hotboard_image/img1) ](https://top.baidu.com/board)
![](https://fyb-pc-static.cdn.bcebos.com/static/asset/icon-same_x)
7904120
热搜指数
![](https://fyb-pc-static.cdn.bcebos.com/static/asset/line-bg_x)
[ 营造风清气正的政治生态  ](https://www.baidu.com/s?wd=%E8%90%A5%E9%80%A0%E9%A3%8E)
近日，会议举行...
[ 2  ![](https://fyb-2.cdn.bcebos.com/hotboard_image/img2) ](https://top.baidu.com/board)
![](https://fyb-pc-static.cdn.bcebos.com/static/asset/icon-same_x)
7809649
热搜指数
[ 央视曝光隔空猥亵  热  ](https://www.baidu.com/s?wd=%E5%A4%AE%E8%A7%86%E6%9B%9D%E5%85%89)
近日，央视曝光隔空猥亵案件...
"""


class IterRankedRowsTest(TestCase):
    def test_weibo(self):
        items = parse_weibo_hotlist(WEIBO_MD)
        self.assertEqual(len(items), 2)          # 第3行无热度 → 跳过
        self.assertEqual(items[0].title, '测试话题一')
        self.assertEqual(items[0].heat_score, 1234567)
        self.assertIn('s.weibo.com', items[0].url)

    def test_baidu_real_structure(self):
        items = parse_baidu_hotlist(BAIDU_MD)
        self.assertEqual(len(items), 2)
        self.assertEqual(items[0].title, '营造风清气正的政治生态')
        self.assertEqual(items[0].heat_score, 7904120)
        self.assertIn('baidu.com/s?wd=', items[0].url)
        self.assertEqual(items[1].title, '央视曝光隔空猥亵')   # 尾部「热」标签被剥离
        self.assertEqual(items[1].heat_score, 7809649)

    def test_parser_registry(self):
        self.assertIsNotNone(get_hotlist_parser('weibo-hot'))
        self.assertIsNone(get_hotlist_parser('no-such'))
