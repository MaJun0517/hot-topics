"""SSE 流式测试（mock agent graph + LLM）"""
import gc
from unittest.mock import patch

from django.db import connections
from django.test import TestCase

from myapp.services.ai_agent.streaming import stream_chat_sync


def _consume(gen):
    """消费 SSE 生成器并清理连接：stream_chat_sync 在独立线程跑 asyncio，ORM 线程
    连接会泄漏，若不强制 close_all + GC，测试库销毁会被残留会话阻塞。"""
    chunks = list(gen)
    connections.close_all()
    gc.collect()
    return chunks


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
            chunks = _consume(stream_chat_sync(1, 1, 'hi', 'fast'))
        self.assertTrue(any('assistant_delta' in c for c in chunks))
        self.assertTrue(any('"done"' in c for c in chunks))
        self.assertEqual(calls['n'], 1)

    def test_interrupt_emits_approval_required(self):
        # langgraph 1.x: interrupt() 在 stream_mode='values' 的 chunk 里以状态键
        # `__interrupt__`（Interrupt 元组）透出，不抛 GraphInterrupt。验证发
        # approval_required 且不发 done。
        import myapp.services.ai_agent.streaming as s
        from langgraph.types import Interrupt

        class FakeGraph:
            async def astream(self, state, config, stream_mode='values'):
                yield ('values',
                       {'messages': [],
                        '__interrupt__': (Interrupt(value={'approval_id': 1, 'tool_name': 'push_feishu'}, id='x'),)})

        async def fake_get_graph():
            return FakeGraph()

        def fake_add_message(*a, **k):
            return {'id': 1}

        with patch('myapp.services.ai_agent.streaming.get_agent_graph', new=fake_get_graph), \
             patch('myapp.services.ai_agent.streaming.add_message', new=fake_add_message), \
             patch('myapp.services.ai_agent.streaming.create_token_usage', new=lambda **k: None):
            chunks = _consume(s.stream_chat_sync(1, 1, 'hi', 'fast'))
        self.assertTrue(any('approval_required' in c for c in chunks))
        self.assertTrue(any('approval_id' in c for c in chunks))
        self.assertFalse(any('"done"' in c for c in chunks))

    def test_run_agent_turn_passes_only_new_user_message(self):
        # review CRITICAL 1：_run_agent_turn 只把本轮新用户消息作为图输入（带稳定 id），
        # 不再重建整段历史；历史由 checkpoint 提供，避免多轮后消息重复。
        import myapp.services.ai_agent.streaming as s
        from langchain_core.messages import HumanMessage

        captured = {}

        class FakeGraph:
            async def astream(self, state, config, stream_mode='values'):
                captured['state'] = state
                captured['config'] = config
                yield ('values', {'messages': [], 'token_usage': {}})

        async def fake_get_graph():
            return FakeGraph()

        def fake_add_message(*a, **k):
            return {'id': 42}

        with patch('myapp.services.ai_agent.streaming.get_agent_graph', new=fake_get_graph), \
             patch('myapp.services.ai_agent.streaming.add_message', new=fake_add_message), \
             patch('myapp.services.ai_agent.streaming.create_token_usage', new=lambda **k: None):
            _consume(s.stream_chat_sync(1, 1, 'hi', 'fast'))
        msgs = captured['state']['messages']
        self.assertEqual(len(msgs), 1)
        self.assertIsInstance(msgs[0], HumanMessage)
        self.assertEqual(msgs[0].content, 'hi')
        self.assertEqual(msgs[0].id, 'user_msg_1_42')
        self.assertEqual(captured['config']['configurable']['thread_id'], '1')

    def test_token_streaming_emits_deltas_and_step_end(self):
        # token 级流式：stream_mode=['messages','values'] 下，messages 模式逐 token 发
        # assistant_delta（空 token 过滤），values 模式标记 step_end，最终 done 带用量。
        import myapp.services.ai_agent.streaming as s
        from langchain_core.messages import AIMessage, AIMessageChunk, ToolMessage

        fake_usage = {'input_tokens': 10, 'output_tokens': 5, 'total_tokens': 15, 'cache_read_tokens': 0}
        captured = {}

        class FakeGraph:
            async def astream(self, state, config, stream_mode='values'):
                captured['mode'] = stream_mode
                yield ('messages', (AIMessageChunk(content='你'), {}))
                yield ('messages', (AIMessageChunk(content='好'), {}))
                yield ('messages', (AIMessageChunk(content=''), {}))  # 空 token 应被忽略
                # 工具结果也是 messages 模式的 chunk，但必须被过滤（不是流式文本）
                yield ('messages', (ToolMessage(content='{"count": 10}', tool_call_id='c1', name='query_hot_topics'), {}))
                yield ('values', {'messages': [AIMessage(content='你好')], 'token_usage': fake_usage})

        async def fake_get_graph():
            return FakeGraph()

        def fake_add_message(*a, **k):
            return {'id': 7}

        with patch('myapp.services.ai_agent.streaming.get_agent_graph', new=fake_get_graph), \
             patch('myapp.services.ai_agent.streaming.add_message', new=fake_add_message), \
             patch('myapp.services.ai_agent.streaming.create_token_usage', new=lambda **k: None):
            chunks = _consume(s.stream_chat_sync(1, 1, 'hi', 'fast'))
        self.assertEqual(captured['mode'], ['messages', 'values'])
        deltas = [c for c in chunks if '"assistant_delta"' in c]
        self.assertEqual(len(deltas), 2)  # '你' + '好'，空 token 被过滤
        self.assertIn('"你"', deltas[0])
        self.assertIn('"好"', deltas[1])
        self.assertTrue(any('"step_end"' in c for c in chunks))
        self.assertTrue(any('"done"' in c for c in chunks))

    def test_tool_event_dedup(self):
        # stream_mode='values' 每步产完整快照，同一 ToolMessage（带 artifact）会重复出现；
        # 验证每个 tool 事件只发一次。
        import myapp.services.ai_agent.streaming as s
        from langchain_core.messages import ToolMessage

        tm = ToolMessage(content='ok', tool_call_id='call_1', name='query_hot_topics',
                         artifact={'tool': {'name': 'query_hot_topics', 'arguments': {},
                                            'result': {'count': 3}, 'latency_ms': 5, 'status': 'success'}})

        class FakeGraph:
            async def astream(self, state, config, stream_mode='values'):
                yield ('values', {'messages': [tm], 'token_usage': {}})
                yield ('values', {'messages': [tm], 'token_usage': {}})

        async def fake_get_graph():
            return FakeGraph()

        def fake_add_message(*a, **k):
            return {'id': 1}

        with patch('myapp.services.ai_agent.streaming.get_agent_graph', new=fake_get_graph), \
             patch('myapp.services.ai_agent.streaming.add_message', new=fake_add_message), \
             patch('myapp.services.ai_agent.streaming.create_token_usage', new=lambda **k: None):
            chunks = _consume(s.stream_chat_sync(1, 1, 'hi', 'fast'))
        tool_events = [c for c in chunks if '"event": "tool"' in c]
        self.assertEqual(len(tool_events), 1)
        self.assertTrue(any('"done"' in c for c in chunks))
