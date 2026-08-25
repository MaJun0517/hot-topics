"""多轮对话集成测试 — 验证 turn 2 LLM 收到完整历史且无重复消息 / 无孤儿 ToolMessage。

对应 review CRITICAL 1：_run_agent_turn 不再重建整段历史作为图输入，历史由 checkpoint
提供，add_messages reducer 只追加本轮新用户消息。
"""
from unittest.mock import patch

from django.contrib.auth.models import User
from django.test import TransactionTestCase, override_settings
from langchain_core.messages import AIMessage, HumanMessage, SystemMessage, ToolMessage
from langgraph.checkpoint.memory import MemorySaver

from myapp.services.ai_agent.agent_graph import build_agent_graph
from myapp.services.ai_agent.repo import create_conversation
from myapp.tests._ai_async import _sync_run, run_async


class _StatefulLLM:
    """按调用序号返回固定答复；记录每次收到的消息列表。"""

    def __init__(self, plans):
        self._plans = list(plans)
        self.captured = []

    def bind_tools(self, tools):
        return self

    async def ainvoke(self, messages):
        self.captured.append(list(messages))
        return self._plans.pop(0)


@override_settings(AI_CONTEXT_SUMMARY_ENABLED=False)
class MultiTurnTest(TransactionTestCase):
    def setUp(self):
        self.u = User.objects.create_user(username='mt', password='p')
        self.c = create_conversation(self.u.id)
        self.thread_id = str(self.c.id)

    def _base_state(self):
        return {'conversation_id': self.c.id, 'user_id': self.u.id,
                'tool_rounds': 0, 'token_usage': {},
                'context_summary': None, 'context_compact_count': 0, 'model': 'fast'}

    def _collect(self, graph, state):
        chunks = []

        async def _run():
            async for chunk in graph.astream(state, config={'configurable': {'thread_id': self.thread_id}},
                                             stream_mode='values'):
                chunks.append(chunk)

        run_async(_run())
        return chunks

    def test_two_turns_no_duplicate_history_and_no_orphan_tool_message(self):
        # turn 1: 提问 → LLM 返回带工具调用的 AIMessage → tools_node 执行 read 工具 → LLM 最终答复
        # turn 2: 新提问 → LLM 最终答复（不应重复任何 turn-1 消息）
        llm = _StatefulLLM([
            AIMessage(content='', tool_calls=[
                {'name': 'query_hot_topics', 'args': {'platform': 'weibo'},
                 'id': 'call_1', 'type': 'tool_call'}]),
            AIMessage(content='这是微博热点'),
            AIMessage(content='收到你的第二问'),
        ])
        graph = build_agent_graph(MemorySaver())
        with patch('myapp.services.ai_agent.agent_graph.get_fast_llm', return_value=llm), \
             patch('myapp.services.ai_agent.agent_graph.get_reason_llm', return_value=llm), \
             patch('myapp.services.ai_agent.agent_graph._run_sync', new=_sync_run):
            self._collect(graph, {'messages': [HumanMessage(content='看看微博热点', id='user_msg_1')],
                                  **self._base_state()})
            self._collect(graph, {'messages': [HumanMessage(content='第二问', id='user_msg_2')],
                                  **self._base_state()})

        self.assertEqual(len(llm.captured), 3)  # turn1 agent ×2 + turn2 agent ×1
        received = llm.captured[2]
        self.assertIsInstance(received[0], SystemMessage)  # agent_node 调用点前插 System

        # turn-1 的每条消息在 turn 2 恰好出现一次（无重复）
        contents = [m.content for m in received]
        self.assertEqual(contents.count('看看微博热点'), 1)
        self.assertEqual(contents.count('第二问'), 1)
        self.assertEqual(contents.count('这是微博热点'), 1)

        # 带 tool_calls 的 AIMessage 恰好一次，ToolMessage 恰好一次且匹配（无孤儿）
        tool_call_msgs = [m for m in received if isinstance(m, AIMessage) and getattr(m, 'tool_calls', None)]
        tool_msgs = [m for m in received if isinstance(m, ToolMessage)]
        self.assertEqual(len(tool_call_msgs), 1)
        self.assertEqual(len(tool_msgs), 1)
        self.assertEqual(tool_msgs[0].tool_call_id, 'call_1')
        call_ids = {tc['id'] for m in tool_call_msgs for tc in m.tool_calls}
        self.assertEqual(call_ids, {tm.tool_call_id for tm in tool_msgs})

        # 所有带 id 的消息 id 唯一（证明 reducer 未追加重复副本）
        ids = [m.id for m in received if getattr(m, 'id', None)]
        self.assertEqual(len(ids), len(set(ids)))
