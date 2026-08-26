"""热榜页解析器测试"""
from django.test import TestCase
from myapp.services.collectors.hotlist_parsers import (
    get_hotlist_parser, parse_weibo_hotlist, parse_baidu_hotlist,
    parse_douyin_hotlist,
)

# 抖音热榜渲染 markdown（firecrawl waitFor=8000 实测结构：排名行→标题行→热度行，块间空行）
DOUYIN_MD = """# 抖音热榜

- ![](.../up.svg)

[**置顶banner**](https://www.douyin.com/hot/1/xxx)

- ![](.../hot_top1.svg)

[**台风测试**](https://www.douyin.com/hot/2/xxx)

11281.4K热度

- 4

[**白泽杯**](https://www.douyin.com/hot/3/xxx)![](.../hot_new.png)

11049.7K热度

- 5

[**第三条**](https://www.douyin.com/hot/4/xxx)

10426.7K热度
"""

# 抖音热榜渲染 markdown（crawl4ai timeout:8000 实测结构：排名行 `* N`/`* ![](...)` → `### [标题](url)` 可带尾部图标 → `万热度`）
C4AI_DOUYIN_MD = """# 抖音热榜
  * ![](.../icons/hot/up.svg)
### [置顶banner](https://www.douyin.com/hot/1/xxx)
  * ![](.../icons/hot/hot_top1.svg)
### [台风测试](https://www.douyin.com/hot/2/xxx)![](.../icons/hot/hot_new.png)
1211.8万热度
  * 4
### [白泽杯](https://www.douyin.com/hot/3/xxx)
1104.9万热度
  * 5
### [第三条](https://www.douyin.com/hot/4/xxx)![](.../icons/hot/hot_hot.png)
1042.6万热度
"""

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

    def test_douyin(self):
        items = parse_douyin_hotlist(DOUYIN_MD)
        self.assertEqual(len(items), 3)                 # 置顶 banner（无热度）被跳过
        self.assertEqual(items[0].title, '台风测试')
        self.assertEqual(items[0].heat_score, 11281400)  # 11281.4K → *1000
        self.assertIn('www.douyin.com/hot/', items[0].url)
        self.assertEqual(items[1].title, '白泽杯')
        self.assertEqual(items[1].heat_score, 11049700)
        self.assertEqual(items[2].heat_score, 10426700)

    def test_douyin_crawl4ai_structure(self):
        items = parse_douyin_hotlist(C4AI_DOUYIN_MD)
        self.assertEqual(len(items), 3)                  # 置顶 banner（无热度）被跳过
        self.assertEqual(items[0].title, '台风测试')      # 尾部图标被忽略、无 ** 残留
        self.assertEqual(items[0].heat_score, 12118000)  # 1211.8万 → *10000
        self.assertIn('www.douyin.com/hot/', items[0].url)
        self.assertEqual(items[1].title, '白泽杯')
        self.assertEqual(items[1].heat_score, 11049000)
        self.assertEqual(items[2].heat_score, 10426000)

    def test_douyin_registered(self):
        self.assertIsNotNone(get_hotlist_parser('douyin-hot'))
