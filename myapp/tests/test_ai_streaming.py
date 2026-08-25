"""SSE 流式测试（mock agent graph + LLM）"""
from unittest.mock import patch

from django.test import TestCase

from myapp.services.ai_agent.streaming import stream_chat_sync


class StreamChatTest(TestCase):
    def test_yields_sse(self):
        # mock 掉异步 agent 跑轮，改为直接往 queue 推事件
        import myapp.services.ai_agent.streaming as s
        calls = {'n': 0}
        def fake_run(conversation_id, user_id, message, model, q):
            async def _fake():
                calls['n'] += 1
                q.put('data: {"event": "assistant_delta", "delta": "你好"}\n\n')
                q.put('data: {"event": "done", "message_id": 1}\n\n')
                q.put(None)
            return _fake()
        with patch('myapp.services.ai_agent.streaming._run_agent_turn', new=fake_run):
            chunks = list(stream_chat_sync(1, 1, 'hi', 'fast'))
        self.assertTrue(any('assistant_delta' in c for c in chunks))
        self.assertTrue(any('"done"' in c for c in chunks))
        self.assertEqual(calls['n'], 1)
