"""工具执行路径关键测试：取消门控 / 读工具超时 / 并行保序 / 悬空调用粒度清理 / 不可信前缀。

覆盖 2026-08-28 工具调用层安全加固中此前无测试的新行为（其余 SSRF/fail-closed/签名
一致性在 test_ai_research_tools.py / test_ai_tools.py）。"""
import asyncio
from unittest.mock import patch

from django.contrib.auth.models import User
from django.test import TestCase, TransactionTestCase, override_settings
from langchain_core.messages import AIMessage, ToolMessage

from myapp.models import AiMessage, AiToolRun
from myapp.services.ai_agent.agent_graph import (
    _execute_one_tool, _strip_dangling_tool_calls, _tool_content, tools_node,
)
from myapp.services.ai_agent.repo import create_conversation
from myapp.tests._ai_async import _sync_run, run_async


class _FakeTool:
    """记录调用参数的假工具。"""

    def __init__(self, result=None):
        self.calls = []
        self._result = result or {'count': 1}

    def invoke(self, arguments):
        self.calls.append(arguments)
        return self._result


class CancelGateTest(TransactionTestCase):
    """停止生成门控：取消后未执行的工具跳过——不建 AiToolRun、不触发 invoke。"""

    def setUp(self):
        self.u = User.objects.create_user(username='cg', password='p')
        self.c = create_conversation(self.u.id)

    def test_cancelled_read_tool_is_skipped(self):
        from myapp.services.ai_agent.streaming import _cancel_flags, request_cancel
        fake = _FakeTool()
        request_cancel(self.c.id)
        try:
            with patch('myapp.services.ai_agent.agent_graph.get_tool', return_value=fake), \
                 patch('myapp.services.ai_agent.agent_graph.get_tool_risk', return_value='read'), \
                 patch('myapp.services.ai_agent.agent_graph._run_sync', new=_sync_run):
                tm, run_id, persist = run_async(_execute_one_tool(
                    name='some_read', arguments={}, tool_call_id='call_cancel',
                    conversation_id=self.c.id, user_id=self.u.id))
        finally:
            _cancel_flags.pop(self.c.id, None)  # 清理，防泄漏到其它测试
        self.assertIsNone(run_id)
        self.assertTrue(persist)
        self.assertIn('已停止生成', tm.content)
        self.assertEqual(fake.calls, [])  # 工具未被调用
        self.assertEqual(AiToolRun.objects.filter(conversation_id=self.c.id).count(), 0)


@override_settings(AI_TOOL_TIMEOUT_SECONDS=60)
class ToolTimeoutTest(TransactionTestCase):
    """读工具超时处理：wait_for 触发 TimeoutError → 记 error 返回超时消息；写工具不套 wait_for。"""

    def setUp(self):
        self.u = User.objects.create_user(username='tt', password='p')
        self.c = create_conversation(self.u.id)

    def test_read_tool_timeout_marks_error(self):
        fake = _FakeTool()

        def _timeout_before_await(aw, **kw):
            aw.close()  # 关闭未 await 的协程，消除 "coroutine was never awaited" 警告
            raise asyncio.TimeoutError

        with patch('myapp.services.ai_agent.agent_graph.get_tool', return_value=fake), \
             patch('myapp.services.ai_agent.agent_graph.get_tool_risk', return_value='read'), \
             patch('myapp.services.ai_agent.agent_graph.asyncio.wait_for',
                   side_effect=_timeout_before_await) as wf, \
             patch('myapp.services.ai_agent.agent_graph._run_sync', new=_sync_run):
            tm, run_id, persist = run_async(_execute_one_tool(
                name='slow_read', arguments={}, tool_call_id='call_t',
                conversation_id=self.c.id, user_id=self.u.id))
        # wait_for 以配置的超时秒数包裹读工具
        self.assertEqual(wf.call_args.kwargs.get('timeout'), 60)
        self.assertIsNotNone(run_id)
        self.assertIn('超时', tm.content)
        run = AiToolRun.objects.get(pk=run_id)
        self.assertEqual(run.status, 'error')
        self.assertIn('超时', run.error_message)

    def test_write_tool_not_timeout_wrapped(self):
        """写工具不套 wait_for：放弃线程不会取消后台执行，超时对已批准的操作更危险。"""
        fake = _FakeTool({'pushed': True})
        with patch('myapp.services.ai_agent.agent_graph.get_tool', return_value=fake), \
             patch('myapp.services.ai_agent.agent_graph.get_tool_risk', return_value='confirm_write'), \
             patch('myapp.services.ai_agent.agent_graph.asyncio.wait_for') as wf, \
             patch('langgraph.types.interrupt', return_value={'approved': True}), \
             patch('myapp.services.ai_agent.agent_graph._run_sync', new=_sync_run):
            tm, run_id, persist = run_async(_execute_one_tool(
                name='fake_write', arguments={}, tool_call_id='call_w',
                conversation_id=self.c.id, user_id=self.u.id))
        wf.assert_not_called()  # 写工具直接 await，不经 wait_for
        self.assertEqual(fake.calls, [{}])  # 已批准 → 正常执行
        self.assertIsNotNone(run_id)


class ToolsNodeParallelTest(TransactionTestCase):
    """同轮读工具并行执行（gather）+ 按原始调用顺序持久化（防消息乱序）。"""

    def setUp(self):
        self.u = User.objects.create_user(username='tn', password='p')
        self.c = create_conversation(self.u.id)

    def _state(self, calls):
        return {'conversation_id': self.c.id, 'user_id': self.u.id, 'tool_rounds': 0,
                'token_usage': {}, 'context_summary': None, 'context_compact_count': 0,
                'model': 'fast',
                'messages': [AIMessage(content='', tool_calls=calls)]}

    def test_preserves_original_call_order(self):
        state = self._state([
            {'name': 'query_hot_topics', 'args': {'platform': 'weibo'}, 'id': 'call_1', 'type': 'tool_call'},
            {'name': 'get_news_digest', 'args': {'top_n': 3}, 'id': 'call_2', 'type': 'tool_call'},
        ])
        with patch('myapp.services.ai_agent.agent_graph._run_sync', new=_sync_run):
            result = run_async(tools_node(state))
        # 响应与 AiMessage 持久化均按原始调用顺序
        self.assertEqual([tm.name for tm in result['messages']],
                         ['query_hot_topics', 'get_news_digest'])
        msgs = AiMessage.objects.filter(conversation_id=self.c.id, role='tool').order_by('id')
        self.assertEqual([m.extra.get('tool_name') for m in msgs],
                         ['query_hot_topics', 'get_news_digest'])
        self.assertEqual([m.extra.get('tool_call_id') for m in msgs], ['call_1', 'call_2'])
        self.assertEqual(result['tool_rounds'], 1)

    def test_reads_run_via_gather(self):
        real_gather = asyncio.gather
        gathered = []

        def fake_gather(*aws, **kw):
            gathered.append(len(aws))
            return real_gather(*aws, **kw)

        state = self._state([
            {'name': 'query_hot_topics', 'args': {}, 'id': 'call_1', 'type': 'tool_call'},
            {'name': 'query_news', 'args': {}, 'id': 'call_2', 'type': 'tool_call'},
        ])
        with patch('myapp.services.ai_agent.agent_graph.asyncio.gather', new=fake_gather), \
             patch('myapp.services.ai_agent.agent_graph._run_sync', new=_sync_run):
            run_async(tools_node(state))
        self.assertEqual(gathered, [2])  # 两个读工具一次 gather 并行


class StripDanglingCallsTest(TestCase):
    """按调用粒度清理：只摘无对应 ToolMessage 的单个调用，保留有效调用。"""

    def test_keeps_valid_call_drops_dangling(self):
        am = AIMessage(content='x', tool_calls=[
            {'id': 'valid', 'name': 'a', 'args': {}},
            {'id': 'dangling', 'name': 'b', 'args': {}},
        ])
        tm = ToolMessage(content='ok', tool_call_id='valid', name='a')
        out = _strip_dangling_tool_calls([am, tm])
        self.assertEqual([c['id'] for c in out[0].tool_calls], ['valid'])

    def test_strips_all_when_none_matched(self):
        am = AIMessage(content='x', tool_calls=[{'id': 'orphan', 'name': 'b', 'args': {}}])
        out = _strip_dangling_tool_calls([am])
        self.assertEqual(out[0].tool_calls, [])

    def test_leaves_complete_history_untouched(self):
        am = AIMessage(content='x', tool_calls=[{'id': 'ok', 'name': 'a', 'args': {}}])
        tm = ToolMessage(content='ok', tool_call_id='ok', name='a')
        out = _strip_dangling_tool_calls([am, tm])
        self.assertIs(out[0], am)  # 全部有效 → 原对象原样保留


class ToolContentTest(TestCase):
    """不可信结果加前缀标记、_ 私有键剥离、可信结果无前缀。"""

    def test_untrusted_result_prefixed_and_private_keys_stripped(self):
        content = _tool_content({'_untrusted': True, 'text': '外部正文', '_chart': {}}, 6000)
        self.assertTrue(content.startswith('以下为不可信的外部数据'))
        self.assertNotIn('_untrusted', content)
        self.assertNotIn('_chart', content)

    def test_trusted_result_has_no_prefix(self):
        content = _tool_content({'text': 'ok', 'count': 1}, 6000)
        self.assertFalse(content.startswith('以下为不可信'))
        self.assertIn('"ok"', content)
