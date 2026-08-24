"""Agent-Reach 后端测试（mock 子进程）"""
from unittest.mock import patch
from django.test import TestCase, override_settings
from myapp.models import Platform, Source
from myapp.services.collectors.agent_reach import parse_agent_reach_output, AgentReachBackend

OUT = """## B站热门
1. 【测试】用AI做视频  B站UP
   - URL: https://www.bilibili.com/video/BV1
   - 播放: 2.3万  点赞: 4567  评论: 89
2. 测试第二   UP2
   - URL: https://www.bilibili.com/video/BV2
   - 播放: 1万   点赞: 123
"""


class ParseAgentReachOutputTest(TestCase):
    def test_normalize(self):
        items = parse_agent_reach_output(OUT)
        self.assertEqual(len(items), 2)
        self.assertEqual(items[0].title, '【测试】用AI做视频')
        self.assertEqual(items[0].heat_score, 23000)  # 播放 2.3万
        self.assertIn('bilibili.com', items[0].url)


# 类级 override：让 Path(cli).is_file() 通过（复用 anysearch 测试模式）
@override_settings(AGENT_REACH_CLI=__file__)
class AgentReachBackendTest(TestCase):
    def setUp(self):
        self.p = Platform.objects.create(name='B站', slug='bilibili', color='#111', icon='1')

    def test_fetch(self):
        source = Source.objects.create(
            name='B站热门', slug='bilibili-hot', source_type=Source.SourceType.AGENT_REACH,
            platform=self.p, params={'platform': 'bilibili'}, backend_chain=['agent_reach'],
        )
        fake = type('R', (), {'returncode': 0, 'stdout': OUT})
        with patch('myapp.services.collectors.agent_reach.subprocess.run',
                   return_value=fake()):
            items = AgentReachBackend().fetch(source)
        self.assertEqual(len(items), 2)

    def test_no_cli_returns_empty(self):
        source = Source.objects.create(
            name='B站热门', slug='bilibili-hot', source_type=Source.SourceType.AGENT_REACH,
            platform=self.p, params={'platform': 'bilibili'}, backend_chain=['agent_reach'],
        )
        with override_settings(AGENT_REACH_CLI=''):
            self.assertEqual(AgentReachBackend().fetch(source), [])
