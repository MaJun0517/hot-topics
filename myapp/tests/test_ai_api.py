"""AI 工作台 API 测试"""
import json
import queue
from unittest.mock import patch

from django.contrib.auth.models import User
from django.test import TestCase, TransactionTestCase, override_settings
from rest_framework.test import APIClient
from myapp.models import AiConversation
from myapp.tests._ai_async import _sync_run, run_async


def _drain(q):
    chunks = []
    while True:
        item = q.get()
        if item is None:
            break
        chunks.append(item)
    return chunks


def _events(chunks):
    events = []
    for c in chunks:
        if c.startswith('data: '):
            events.append(json.loads(c[len('data: '):].strip()))
    return events


class AiApiTest(TestCase):
    def setUp(self):
        self.u = User.objects.create_user(username='a', password='p')
        self.c = APIClient()
        self.c.force_authenticate(user=self.u)

    def test_conversation_crud(self):
        r = self.c.post('/api/ai/conversations/', {'title': '会话'})
        self.assertEqual(r.status_code, 201)
        cid = r.json()['id']
        self.assertEqual(self.c.get('/api/ai/conversations/').status_code, 200)
        r = self.c.put(f'/api/ai/conversations/{cid}/', {'title': '新标题'}, format='json')
        self.assertEqual(r.json()['title'], '新标题')
        self.assertEqual(self.c.delete(f'/api/ai/conversations/{cid}/').status_code, 204)

    def test_reports_download_blocks_traversal(self):
        r = self.c.get('/api/ai/reports/download/..%2F..%2Fetc%2Fpasswd/')
        self.assertIn(r.status_code, (400, 404))

    def test_usage_summary(self):
        r = self.c.get('/api/ai/usage/summary/')
        self.assertEqual(r.status_code, 200)
        self.assertIn('totals', r.json())

    def test_usage_summary_days_garbage_defaults_30(self):
        r = self.c.get('/api/ai/usage/summary/?days=abc')
        self.assertEqual(r.status_code, 200)
        self.assertIn('totals', r.json())

    def test_pending_approval(self):
        c = AiConversation.objects.create(user=self.u, title='c')
        from myapp.models import AiApproval
        AiApproval.objects.create(conversation=c, tool_name='push_feishu', description='推送速报')
        r = self.c.get(f'/api/ai/conversations/{c.id}/pending-approval/')
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r.json()['tool_name'], 'push_feishu')
        # 无权用户读不到
        other = User.objects.create_user(username='b', password='p')
        self.c2 = APIClient()
        self.c2.force_authenticate(user=other)
        self.assertEqual(self.c2.get(f'/api/ai/conversations/{c.id}/pending-approval/').status_code, 404)


class AiStreamHttpTest(TestCase):
    """SSE HTTP 端点测试（patch stream 生成器，避免真实网络/DB 图）。"""

    def setUp(self):
        self.u = User.objects.create_user(username='sse', password='p')
        self.c = APIClient()
        self.c.force_authenticate(user=self.u)
        self.conv = AiConversation.objects.create(user=self.u, title='c')

    def test_stream_non_empty_returns_event_stream(self):
        def fake_stream(*a, **k):
            yield 'data: {"event": "done", "message_id": 1}\n\n'
        with patch('myapp.views.stream_chat_sync', new=fake_stream):
            r = self.c.post(f'/api/ai/conversations/{self.conv.id}/stream/',
                            {'message': 'hi'}, format='json')
        self.assertEqual(r.status_code, 200)
        self.assertTrue(r['Content-Type'].startswith('text/event-stream'))
        self.assertContains(r, 'done')

    def test_stream_empty_message_400(self):
        r = self.c.post(f'/api/ai/conversations/{self.conv.id}/stream/',
                        {'message': '   '}, format='json')
        self.assertEqual(r.status_code, 400)

    def test_stream_daily_request_limit_429(self):
        # 今日已有 200 条 user 消息 → 拒绝
        from myapp.models import AiMessage
        for i in range(200):
            AiMessage.objects.create(conversation=self.conv, role='user', content=f'm{i}')
        r = self.c.post(f'/api/ai/conversations/{self.conv.id}/stream/',
                        {'message': 'hi'}, format='json')
        self.assertEqual(r.status_code, 429)
        self.assertIn('已达上限', r.json()['detail'])

    def test_stream_daily_token_limit_429(self):
        from myapp.models import AiUsage
        AiUsage.objects.create(user=self.u, conversation=self.conv, model='fast', total_tokens=1000000)
        r = self.c.post(f'/api/ai/conversations/{self.conv.id}/stream/',
                        {'message': 'hi'}, format='json')
        self.assertEqual(r.status_code, 429)
        self.assertIn('token', r.json()['detail'])

    def test_approval_resolve_owner_200_event_stream(self):
        from myapp.models import AiApproval
        a = AiApproval.objects.create(conversation=self.conv, tool_name='push_feishu', description='d')
        def fake_resolve(*a_, **k):
            yield 'data: {"event": "done", "message_id": null}\n\n'
        with patch('myapp.views.stream_approval_resolve_sync', new=fake_resolve):
            r = self.c.post(f'/api/ai/approvals/{a.id}/resolve/', {'approve': True}, format='json')
        self.assertEqual(r.status_code, 200)
        self.assertTrue(r['Content-Type'].startswith('text/event-stream'))

    def test_approval_resolve_non_owner_404(self):
        from myapp.models import AiApproval
        a = AiApproval.objects.create(conversation=self.conv, tool_name='push_feishu', description='d')
        other = User.objects.create_user(username='other2', password='p')
        c2 = APIClient()
        c2.force_authenticate(user=other)
        r = c2.post(f'/api/ai/approvals/{a.id}/resolve/', {'approve': True}, format='json')
        self.assertEqual(r.status_code, 404)


@override_settings(AI_CONTEXT_SUMMARY_ENABLED=False)
class AiApprovalE2ETest(TransactionTestCase):
    """端到端审批流：真实 MemorySaver 图 + mock LLM/工具，验证 approval_required → 批准 → done。

    用 TransactionTestCase（数据直接提交，async 上下文连接可见）+ 同步 _run_sync 替身 +
    结束后关闭 async 上下文连接，避免测试库无法销毁。
    """

    def setUp(self):
        self.u = User.objects.create_user(username='approver', password='p')

    def test_approval_resume_runs_tool_once(self):
        from langchain_core.messages import AIMessage
        from langgraph.checkpoint.memory import MemorySaver

        import myapp.services.ai_agent.agent_graph as agent_graph_mod
        import myapp.services.ai_agent.streaming as streaming_mod
        from myapp.models import AiApproval
        from myapp.services.ai_agent.agent_graph import build_agent_graph
        from myapp.services.ai_agent.repo import create_conversation

        c = create_conversation(self.u.id)

        class _ApprovalLLM:
            def __init__(self):
                self.calls = 0

            def bind_tools(self, tools):
                return self

            async def ainvoke(self, messages):
                self.calls += 1
                if self.calls == 1:
                    return AIMessage(content='', tool_calls=[
                        {'name': 'push_feishu', 'args': {}, 'id': 'call_approve', 'type': 'tool_call'}])
                return AIMessage(content='已推送速报到飞书')

        graph = build_agent_graph(MemorySaver())
        llm = _ApprovalLLM()

        async def _fake_get_graph():
            return graph

        with patch.object(agent_graph_mod, 'get_fast_llm', return_value=llm), \
             patch.object(agent_graph_mod, 'get_reason_llm', return_value=llm), \
             patch.object(agent_graph_mod, '_run_sync', new=_sync_run), \
             patch.object(streaming_mod, 'get_agent_graph', new=_fake_get_graph), \
             patch('myapp.services.ai_agent.tools.push_feishu', return_value={'pushed': True}) as push_mock:
            # 第 1 轮：confirm_write → approval_required，不发 done
            q = queue.Queue()
            run_async(streaming_mod._run_agent_turn(c.id, self.u.id, '帮我推送速报', 'fast', q))
            turn1 = _events(_drain(q))
            self.assertTrue(any(e.get('event') == 'approval_required' for e in turn1), turn1)
            self.assertFalse(any(e.get('event') == 'done' for e in turn1))
            approval_id = next(e.get('approval_id') for e in turn1 if e.get('event') == 'approval_required')
            self.assertIsNotNone(approval_id)

            # 第 2 轮：批准后续跑 → done，且工具只执行一次
            q2 = queue.Queue()
            run_async(streaming_mod._resume_approval(c.id, self.u.id, approval_id, True, q2))
            turn2 = _events(_drain(q2))
        self.assertTrue(any(e.get('event') == 'done' for e in turn2), turn2)
        push_mock.assert_called_once()
        self.assertEqual(AiApproval.objects.get(pk=approval_id).status, AiApproval.Status.APPROVED)


@override_settings(AI_CONTEXT_SUMMARY_ENABLED=False)
class AiNewConversationE2ETest(TransactionTestCase):
    """新建会话 → 首条消息 → 读工具执行 → done：走真实 streaming(_run_agent_turn) + MemorySaver 图。

    覆盖"新建会话"的完整生产路径（agent_node → 并行 tools_node → agent_node → 事件流），
    验证读工具不弹审批、tool 事件发射、会话消息按序持久化。
    """

    def setUp(self):
        self.u = User.objects.create_user(username='fresh', password='p')

    def test_fresh_conversation_first_message_runs_read_tool(self):
        from langchain_core.messages import AIMessage
        from langgraph.checkpoint.memory import MemorySaver

        import myapp.services.ai_agent.agent_graph as agent_graph_mod
        import myapp.services.ai_agent.streaming as streaming_mod
        from myapp.models import AiMessage
        from myapp.services.ai_agent.agent_graph import build_agent_graph
        from myapp.services.ai_agent.repo import create_conversation

        c = create_conversation(self.u.id)  # 全新会话

        class _ReadToolLLM:
            def __init__(self):
                self.calls = 0

            def bind_tools(self, tools):
                return self

            async def ainvoke(self, messages):
                self.calls += 1
                if self.calls == 1:
                    return AIMessage(content='', tool_calls=[
                        {'name': 'query_hot_topics', 'args': {'platform': 'weibo'},
                         'id': 'call_read', 'type': 'tool_call'}])
                return AIMessage(content='微博最新热点是……')

        llm = _ReadToolLLM()
        graph = build_agent_graph(MemorySaver())

        async def _fake_get_graph():
            return graph

        with patch.object(agent_graph_mod, 'get_fast_llm', return_value=llm), \
             patch.object(agent_graph_mod, 'get_reason_llm', return_value=llm), \
             patch.object(agent_graph_mod, '_run_sync', new=_sync_run), \
             patch.object(streaming_mod, 'get_agent_graph', new=_fake_get_graph):
            q = queue.Queue()
            run_async(streaming_mod._run_agent_turn(c.id, self.u.id, '看看微博热点', 'fast', q))
            events = _events(_drain(q))

        # 读工具事件发射（含 tool_name），不弹审批
        self.assertTrue(
            any(e.get('event') == 'tool' and e.get('tool_name') == 'query_hot_topics' for e in events), events)
        self.assertFalse(any(e.get('event') == 'approval_required' for e in events))
        # done 事件携带用量
        done = next(e for e in events if e.get('event') == 'done')
        self.assertIn('usage', done)
        # 会话消息按序持久化：user → assistant(带 tool_calls) → tool → assistant(答复)
        roles = list(AiMessage.objects.filter(conversation_id=c.id).order_by('id')
                     .values_list('role', flat=True))
        self.assertEqual(roles[0], 'user')
        self.assertEqual(roles[1], 'assistant')
        self.assertEqual(roles[2], 'tool')
        self.assertEqual(roles[3], 'assistant')
