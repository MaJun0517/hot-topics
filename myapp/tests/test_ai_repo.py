"""AI 会话仓储测试"""
from django.contrib.auth.models import User
from django.test import TestCase
from myapp.models import AiConversation, AiMessage, AiToolRun
from myapp.services.ai_agent.repo import (
    create_conversation, list_conversations, get_conversation,
    rename_conversation, delete_conversation, add_message, list_messages,
    create_tool_run, finish_tool_run, messages_to_langchain,
)


class RepoTest(TestCase):
    def setUp(self):
        self.u = User.objects.create_user(username='r', password='p')

    def test_crud(self):
        c = create_conversation(self.u.id)
        self.assertEqual(c.title, '新对话')
        self.assertEqual(list_conversations(self.u.id).count(), 1)
        self.assertIsNotNone(get_conversation(c.id, self.u.id))
        self.assertIsNone(get_conversation(c.id, self.u.id + 999))

    def test_rename_and_delete(self):
        c = create_conversation(self.u.id)
        rename_conversation(c.id, self.u.id, '标题甲')
        self.assertEqual(AiConversation.objects.get(pk=c.pk).title, '标题甲')
        add_message(c.id, 'user', '你好')
        self.assertEqual(list_messages(c.id).count(), 1)
        self.assertTrue(delete_conversation(c.id, self.u.id))
        self.assertEqual(AiMessage.objects.count(), 0)

    def test_tool_run_lifecycle(self):
        c = create_conversation(self.u.id)
        r = create_tool_run(c.id, 'query_hot_topics', {'platform': 'weibo'})
        self.assertEqual(r.status, 'running')
        finish_tool_run(r.id, result={'count': 3}, latency_ms=10)
        r.refresh_from_db()
        self.assertEqual(r.status, 'success')
        self.assertEqual(r.result, {'count': 3})

    def test_messages_to_langchain(self):
        c = create_conversation(self.u.id)
        add_message(c.id, 'user', '你好')
        add_message(c.id, 'assistant', '你好呀')
        msgs = messages_to_langchain(list_messages(c.id))
        from langchain_core.messages import HumanMessage, AIMessage
        self.assertIsInstance(msgs[0], HumanMessage)
        self.assertIsInstance(msgs[1], AIMessage)

    def test_approval_flow(self):
        from myapp.models import AiApproval
        from myapp.services.ai_agent.repo import create_approval, get_pending_approval, resolve_approval
        c = create_conversation(self.u.id)
        a = create_approval(c.id, 'push_feishu', {}, '推送速报')
        self.assertIsNotNone(get_pending_approval(c.id))
        self.assertIsNone(resolve_approval(a.id, self.u.id + 999, approved=True))  # 非本人
        resolved = resolve_approval(a.id, self.u.id, approved=True)
        self.assertEqual(resolved.status, AiApproval.Status.APPROVED)
        self.assertIsNone(get_pending_approval(c.id))

    def test_daily_usage_boundary(self):
        from datetime import timedelta

        from django.utils import timezone

        from myapp.models import AiUsage
        from myapp.services.ai_agent.repo import get_user_daily_usage
        from myapp.utils.helpers import beijing_day_start

        day_start = beijing_day_start()  # 北京时间今天 00:00 的 UTC naive 瞬间
        before = timezone.make_aware(day_start - timedelta(minutes=1), timezone.UTC)  # 北京昨天 23:59
        after = timezone.make_aware(day_start, timezone.UTC)  # 北京今天 00:00
        older = AiUsage.objects.create(user=self.u, model='fast', total_tokens=100)
        today = AiUsage.objects.create(user=self.u, model='fast', total_tokens=50)
        # auto_now_add 会在 create 时忽略显式传入的 created_at（Django pre_save 强制 timezone.now()），
        # 因此用 queryset.update() 直接钉住 DB 时间戳，绕过 save()/pre_save。
        AiUsage.objects.filter(pk=older.pk).update(created_at=before)
        AiUsage.objects.filter(pk=today.pk).update(created_at=after)
        usage = get_user_daily_usage(self.u.id)
        self.assertEqual(usage['total_tokens'], 50)  # 只有今天(北京 00:00)的行计入
        self.assertEqual(usage['request_count'], 0)  # 无 user 消息，请求数应为 0
