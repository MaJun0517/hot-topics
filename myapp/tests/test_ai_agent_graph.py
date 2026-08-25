"""AI 智能体图测试（token 估算 + 图构建 + 压缩顺序 + prepare_context + 摘要失败降级）"""
import asyncio
from unittest.mock import patch

from django.contrib.auth.models import User
from django.test import TestCase, TransactionTestCase, override_settings
from langchain_core.messages import AIMessage, HumanMessage, RemoveMessage, SystemMessage, ToolMessage
from langgraph.graph.message import add_messages

from myapp.models import AiApproval
from myapp.services.ai_agent.agent_graph import (
    AgentState, SYSTEM_PROMPT, _compact_messages, _estimate_text_tokens,
    _find_approval, _loop_graphs, agent_node, build_agent_graph,
    close_loop_graph, prepare_context,
)
from myapp.services.ai_agent.repo import create_approval, create_conversation, resolve_approval
from myapp.tests._ai_async import _sync_run, run_async


class _FakeResponse:
    content = '此前内容的摘要'
    usage_metadata = {'input_tokens': 5, 'output_tokens': 3, 'total_tokens': 8, 'input_token_details': {}}


class _FakeLLM:
    def __init__(self, exc=None):
        self._exc = exc

    async def ainvoke(self, prompt):
        if self._exc:
            raise self._exc
        return _FakeResponse()


class _CapturingAIModel:
    """捕获传给 ainvoke 的消息列表，返回无 tool_calls 的普通 AIMessage。"""

    def __init__(self):
        self.captured = None

    def bind_tools(self, tools):
        return self

    async def ainvoke(self, messages):
        self.captured = list(messages)
        return AIMessage(content='ok')


def _orig_messages():
    return [
        SystemMessage(content='S0', id='s0'),
        HumanMessage(content='q1', id='q1'),
        AIMessage(content='a1', id='a1'),
        ToolMessage(content='t1', tool_call_id='call_t1', id='t1'),
        HumanMessage(content='q2', id='q2'),
        AIMessage(content='a2', id='a2'),
    ]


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


@override_settings(AI_CONTEXT_SUMMARY_ENABLED=True)
class CompactionOrderTest(TestCase):
    """修复 finding 2：压缩重建后 System 在首位、摘要早于 recent、响应在最后。"""

    def test_compact_order_through_real_reducer(self):
        orig = _orig_messages()
        fake = _FakeLLM()
        with patch('myapp.services.ai_agent.agent_graph.get_fast_llm', return_value=fake):
            compact, summary, compacted, summary_usage, recent_count = asyncio.run(
                _compact_messages(orig, summary=None, recent_count=4,
                                  soft_tokens=1, hard_tokens=1, max_messages=0)
            )
        self.assertTrue(compacted)
        self.assertTrue(summary)
        self.assertEqual(recent_count, 4)
        # 模拟 agent_node 的压缩装配逻辑，走真实的 add_messages reducer
        response = AIMessage(content='最终答复', id='resp')
        removals = [RemoveMessage(id=m.id) for m in orig if m.id]
        merged = add_messages(orig, removals + compact + [response])
        # 1 System + 1 摘要 + 4 recent + 1 response = 7，且无重复/残留旧消息
        self.assertEqual(len(merged), 7)
        self.assertIsInstance(merged[0], SystemMessage)
        self.assertEqual(merged[0].content, SYSTEM_PROMPT)
        summary_idx = next(i for i, m in enumerate(merged)
                           if isinstance(m, HumanMessage) and m.content.startswith('[此前对话摘要]'))
        recent_contents = {m.content for m in orig[-4:]}
        recent_idxs = [i for i, m in enumerate(merged)
                       if m.content in recent_contents
                       and not (isinstance(m, HumanMessage) and m.content.startswith('[此前对话摘要]'))]
        self.assertEqual(len(recent_idxs), 4, merged)
        self.assertTrue(all(summary_idx < i for i in recent_idxs), merged)
        self.assertIsInstance(merged[-1], AIMessage)
        self.assertEqual(merged[-1].content, '最终答复')


@override_settings(AI_CONTEXT_SUMMARY_ENABLED=True)
class SummaryFailureTest(TestCase):
    """修复 finding 3：摘要生成失败时跳过压缩、不中断整轮对话。"""

    def test_summary_failure_returns_uncompacted(self):
        orig = _orig_messages()
        fake = _FakeLLM(exc=RuntimeError('rate limited'))
        with patch('myapp.services.ai_agent.agent_graph.get_fast_llm', return_value=fake):
            messages, summary, compacted, summary_usage, recent_count = asyncio.run(
                _compact_messages(orig, summary=None, recent_count=4,
                                  soft_tokens=1, hard_tokens=1, max_messages=0)
            )
        self.assertFalse(compacted)
        self.assertIs(messages, orig)
        self.assertEqual(recent_count, 4)


class PrepareContextTest(TestCase):
    """修复 gap 4（round 2）：prepare_context 仅空对话注入；非空不触碰 messages 通道。"""

    def test_injects_system_when_empty(self):
        out = prepare_context({'messages': [], 'conversation_id': 1, 'user_id': 1})
        self.assertEqual(len(out['messages']), 1)
        self.assertIsInstance(out['messages'][0], SystemMessage)
        self.assertEqual(out['messages'][0].content, SYSTEM_PROMPT)

    def test_noop_when_system_present(self):
        state = {'messages': [SystemMessage(content=SYSTEM_PROMPT), HumanMessage(content='hi')],
                 'conversation_id': 1, 'user_id': 1}
        self.assertEqual(prepare_context(state), {})

    def test_noop_when_nonempty_without_system(self):
        # prepare_context 不再经 reducer 前插（会追加到末尾/重复），由 agent_node 在
        # LLM 调用点局部保证 System 首位；此处只断言 prepare_context 不触碰非空列表。
        state = {'messages': [HumanMessage(content='hi')], 'conversation_id': 1, 'user_id': 1}
        self.assertEqual(prepare_context(state), {})


class AgentNodeSystemPromptTest(TransactionTestCase):
    """修复 gap 4（round 2）：agent_node 端到端确保 LLM 收到 System 在首位的消息。
    同时验证 assistant 消息被持久化并赋予稳定 id（review IMPORTANT 2）。"""

    def setUp(self):
        self.u = User.objects.create_user(username='asp', password='p')
        self.c = create_conversation(self.u.id)

    def test_llm_receives_system_prompt_first(self):
        state = AgentState(
            messages=[HumanMessage(content='你好')],
            conversation_id=self.c.id, user_id=self.u.id, tool_rounds=0,
            token_usage={'input_tokens': 0, 'output_tokens': 0, 'total_tokens': 0, 'cache_read_tokens': 0},
            context_summary=None, context_compact_count=0, model='fast',
        )
        capturing = _CapturingAIModel()
        with patch('myapp.services.ai_agent.agent_graph.get_fast_llm', return_value=capturing), \
             patch('myapp.services.ai_agent.agent_graph._run_sync', new=_sync_run):
            result = run_async(agent_node(state))
        self.assertIsNotNone(capturing.captured)
        self.assertIsInstance(capturing.captured[0], SystemMessage)
        self.assertEqual(capturing.captured[0].content, SYSTEM_PROMPT)
        self.assertIsInstance(capturing.captured[-1], HumanMessage)
        self.assertEqual(capturing.captured[-1].content, '你好')
        # 持久化 messages 通道未被改动（agent_node 返回的仍是本轮响应）
        self.assertEqual(len(result['messages']), 1)
        # IMPORTANT 2：assistant 消息已落库，且响应 id 与 AiMessage pk 对应
        from myapp.models import AiMessage
        persisted = AiMessage.objects.filter(conversation_id=self.c.id, role='assistant')
        self.assertEqual(persisted.count(), 1)
        self.assertEqual(persisted.first().content, 'ok')
        self.assertEqual(result['messages'][0].id, f'msg_{persisted.first().pk}')


class ExecuteOneToolDedupTest(TransactionTestCase):
    """修复 review IMPORTANT 6：interrupt 重放时同一 read 工具不重复执行。"""

    def setUp(self):
        self.u = User.objects.create_user(username='dedup', password='p')

    def test_replay_skips_duplicate_read_run(self):
        from myapp.models import AiToolRun
        from myapp.services.ai_agent.agent_graph import _execute_one_tool
        c = create_conversation(self.u.id)
        with patch('myapp.services.ai_agent.agent_graph._run_sync', new=_sync_run):
            tm1, run_id1, persist1 = run_async(_execute_one_tool(
                name='query_hot_topics', arguments={'platform': 'weibo'},
                tool_call_id='call_abc', conversation_id=c.id, user_id=self.u.id))
            self.assertIsNotNone(run_id1)
            self.assertTrue(persist1)
            self.assertIn('count', tm1.content)
            # 同一 tool_call_id 重放 → 命中已成功运行，跳过执行且不再建 AiToolRun
            tm2, run_id2, persist2 = run_async(_execute_one_tool(
                name='query_hot_topics', arguments={'platform': 'weibo'},
                tool_call_id='call_abc', conversation_id=c.id, user_id=self.u.id))
            self.assertIsNone(run_id2)
            self.assertFalse(persist2)
            self.assertIn('count', tm2.content)
            self.assertEqual(AiToolRun.objects.filter(conversation_id=c.id, tool_name='query_hot_topics').count(), 1)
            # 不同 tool_call_id 视为不同执行 → 正常执行
            tm3, run_id3, persist3 = run_async(_execute_one_tool(
                name='query_hot_topics', arguments={'platform': 'weibo'},
                tool_call_id='call_def', conversation_id=c.id, user_id=self.u.id))
            self.assertIsNotNone(run_id3)
            self.assertTrue(persist3)
            self.assertEqual(AiToolRun.objects.filter(conversation_id=c.id, tool_name='query_hot_topics').count(), 2)


class ApprovalReuseTest(TestCase):
    """修复 finding 1a：interrupt() 重放时复用已有审批行，避免重复 pending。"""

    def setUp(self):
        self.u = User.objects.create_user(username='agent-graph', password='p')

    def test_replay_reuses_resolved_approval(self):
        c = create_conversation(self.u.id)
        args_key = {'platform': 'weibo', '_tool_call_id': 'call_abc'}
        a1 = create_approval(c.id, 'trigger_refresh', args_key, 'desc')
        resolve_approval(a1.id, self.u.id, approved=True)
        # 模拟 interrupt() 重放：同一 (conversation, tool_name, args_key) 命中同一行
        found = _find_approval(c.id, 'trigger_refresh', args_key)
        self.assertEqual(found.id, a1.id)
        # 不会产生新的 pending 审批行
        self.assertEqual(AiApproval.objects.filter(conversation_id=c.id, status='pending').count(), 0)

    def test_lookup_keys_on_tool_call_id(self):
        c = create_conversation(self.u.id)
        a1 = create_approval(c.id, 'trigger_refresh', {'_tool_call_id': 'call_abc'}, 'desc')
        # 不同 _tool_call_id 命中不同行
        found_other = _find_approval(c.id, 'trigger_refresh', {'_tool_call_id': 'call_def'})
        self.assertIsNone(found_other)
        self.assertEqual(_find_approval(c.id, 'trigger_refresh', {'_tool_call_id': 'call_abc'}).id, a1.id)


class CloseLoopGraphTest(TestCase):
    """修复 review round 3（IMPORTANT）：close_loop_graph 只关闭/逐出当前事件循环的条目，
    不触碰其它在途流的连接；每请求结束后调用以限制 _loop_graphs 增长。"""

    def test_close_loop_graph_evicts_and_closes_current_loop_only(self):
        from unittest.mock import AsyncMock

        cur_conn = AsyncMock()
        stale_conn = AsyncMock()

        class _FakeLoop:
            pass

        async def seed_and_close():
            loop = asyncio.get_running_loop()
            stale = _FakeLoop()  # 模拟已结束的其它循环
            _loop_graphs[id(loop)] = ('graph', cur_conn, loop)
            _loop_graphs[id(stale)] = ('graph2', stale_conn, stale)
            await close_loop_graph()
            # 当前循环条目被逐出且连接被关闭
            self.assertNotIn(id(loop), _loop_graphs)
            cur_conn.close.assert_awaited_once()
            # 其它（已死/外部）循环的条目保持原样，连接不被关闭
            self.assertIn(id(stale), _loop_graphs)
            stale_conn.close.assert_not_awaited()

        asyncio.run(seed_and_close())
        _loop_graphs.clear()  # 避免污染其它测试
