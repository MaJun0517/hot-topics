"""AI 智能体图测试（token 估算 + 图构建，LLM 用 mock）"""
from django.test import TestCase
from myapp.services.ai_agent.agent_graph import _estimate_text_tokens, build_agent_graph, AgentState


class EstimateTokensTest(TestCase):
    def test_cjk_aware(self):
        self.assertGreater(_estimate_text_tokens('你好世界，这是一段中文'), _estimate_text_tokens('hello world'))
        self.assertGreaterEqual(_estimate_text_tokens('你好'), 1)


class BuildGraphTest(TestCase):
    def test_compiles(self):
        graph = build_agent_graph()
        self.assertIsNotNone(graph)
        self.assertIn('agent', {n for n in graph.get_graph().nodes})
        self.assertIn('tools', {n for n in graph.get_graph().nodes})
