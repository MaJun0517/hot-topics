"""抓取器解析逻辑单元测试（Mock HTTP 请求）"""
from unittest.mock import patch, MagicMock
from django.test import TestCase
from myapp.services.scrapers.base import (
    parse_liked_count,
    extract_heat_num,
    parse_anysearch_output,
)


class ParseLikedCountTest(TestCase):
    """小红书 likedCount 解析"""

    def test_int_value(self):
        self.assertEqual(parse_liked_count(12345), 12345)

    def test_float_value(self):
        self.assertEqual(parse_liked_count(3.5), 3)

    def test_wan_string(self):
        self.assertEqual(parse_liked_count('4万'), 40000)

    def test_decimal_wan(self):
        self.assertEqual(parse_liked_count('3.2万'), 32000)

    def test_plain_string(self):
        self.assertEqual(parse_liked_count('999'), 999)

    def test_invalid_string(self):
        self.assertEqual(parse_liked_count('abc'), 0)

    def test_zero(self):
        self.assertEqual(parse_liked_count(0), 0)


class ExtractHeatNumTest(TestCase):
    """热度数值提取"""

    def test_wan_format(self):
        self.assertEqual(extract_heat_num('阅读量 12.5万'), 125000)

    def test_wan_with_comma(self):
        self.assertEqual(extract_heat_num('1,234万次播放'), 12340000)

    def test_redu_format(self):
        self.assertEqual(extract_heat_num('52341 热度'), 52341)

    def test_no_number(self):
        self.assertEqual(extract_heat_num('没有数字'), 0)

    def test_empty_string(self):
        self.assertEqual(extract_heat_num(''), 0)


class ParseAnysearchOutputTest(TestCase):
    """AnySearch Markdown 输出解析"""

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
        text = """### 1. 无链接标题
- 只有摘要没有链接
"""
        items = parse_anysearch_output(text)
        self.assertEqual(len(items), 0)

    def test_image_filtered(self):
        text = """## 搜索结果
### 1. 带图片标题
- **URL**: https://example.com/2
- ![图片描述](https://img.com/pic.png)
- 文字摘要
"""
        items = parse_anysearch_output(text)
        self.assertEqual(len(items), 1)
        self.assertEqual(items[0].title, '带图片标题')


class DouyinScraperTest(TestCase):
    """抖音热榜解析"""

    def test_parse_word_list(self):
        mock_response = MagicMock()
        mock_response.json.return_value = {
            'status_code': 0,
            'word_list': [
                {'word': '测试热点A', 'hot_value': 12345678,
                 'share_url': 'https://douyin.com/xxx', 'position': 1},
                {'word': '测试热点B', 'hot_value': 8765432,
                 'share_url': '', 'position': 2},
            ],
        }
        with patch('myapp.services.scrapers.douyin.SESSION.get',
                   return_value=mock_response):
            from myapp.services.scrapers.douyin import fetch
            items = fetch()
            self.assertEqual(len(items), 2)
            self.assertEqual(items[0].title, '测试热点A')
            self.assertEqual(items[0].heat_score, 12345678)
            self.assertEqual(items[1].heat_score, 8765432)

    def test_empty_list(self):
        mock_response = MagicMock()
        mock_response.json.return_value = {'status_code': 0, 'word_list': []}
        with patch('myapp.services.scrapers.douyin.SESSION.get',
                   return_value=mock_response):
            from myapp.services.scrapers.douyin import fetch
            items = fetch()
            self.assertEqual(len(items), 0)

    def test_hot_level_mapping(self):
        """label=5 → hot_level=5（爆），不写进 summary"""
        mock_response = MagicMock()
        mock_response.json.return_value = {
            'word_list': [{'word': '爆炸性热点', 'hot_value': 999, 'label': 5}],
        }
        with patch('myapp.services.scrapers.douyin.SESSION.get',
                   return_value=mock_response):
            from myapp.services.scrapers.douyin import fetch
            items = fetch()
            self.assertEqual(items[0].hot_level, 5)
            self.assertNotIn('💥', items[0].summary)


class WeiboScraperTest(TestCase):
    """微博热搜解析"""

    def test_parse_realtime(self):
        mock_response = MagicMock()
        mock_response.json.return_value = {
            'data': {
                'realtime': [
                    {'word': '微博热点', 'num': 1762102,
                     'word_scheme': '#微博热点#', 'note': '热搜话题'},
                ],
            },
        }
        with patch('myapp.services.scrapers.weibo.SESSION.get',
                   return_value=mock_response):
            from myapp.services.scrapers.weibo import fetch
            items = fetch()
            self.assertEqual(len(items), 1)
            self.assertEqual(items[0].title, '微博热点')
            self.assertEqual(items[0].heat_score, 1762102)


class ToutiaoScraperTest(TestCase):
    """头条热榜解析"""

    def test_parse_data(self):
        mock_response = MagicMock()
        mock_response.json.return_value = {
            'data': [
                {'Title': '头条热点新闻', 'HotValue': 23574010,
                 'ClusterId': '7652497112878350399', 'Label': '热'},
            ],
        }
        with patch('myapp.services.scrapers.toutiao.SESSION.get',
                   return_value=mock_response):
            from myapp.services.scrapers.toutiao import fetch
            items = fetch()
            self.assertEqual(len(items), 1)
            self.assertEqual(items[0].title, '头条热点新闻')
            self.assertEqual(items[0].heat_score, 23574010)
            self.assertIn('toutiao.com/trending', items[0].url)


class XiaohongshuScraperTest(TestCase):
    """小红书探索页解析"""

    def test_parse_init_state(self):
        page_html = """
        <html><head></head><body>
        <script>window.__INITIAL_STATE__ = {"feed":{"feeds":[
            {"id":"abc123","modelType":"normal",
             "noteCard":{"displayTitle":"小红书笔记标题","type":"normal",
             "user":{"nickName":"测试用户","userId":"u1"},
             "interactInfo":{"likedCount":3456},
             "cover":{"url":"https://img.com/1.jpg","width":1080,"height":1440}},
             "trackId":"t1","ignore":false,"xsecToken":"tok1"}
        ]}}</script>
        </body></html>
        """
        with patch('myapp.services.scrapers.xiaohongshu.SESSION.get',
                   return_value=MagicMock(text=page_html)):
            from myapp.services.scrapers.xiaohongshu import fetch
            items = fetch()
            self.assertGreaterEqual(len(items), 1)
            self.assertEqual(items[0].title, '小红书笔记标题')
            self.assertEqual(items[0].heat_score, 3456)

    def test_no_init_state(self):
        with patch('myapp.services.scrapers.xiaohongshu.SESSION.get',
                   return_value=MagicMock(text='<html><body>No data</body></html>')):
            from myapp.services.scrapers.xiaohongshu import fetch
            items = fetch()
            self.assertEqual(len(items), 0)
