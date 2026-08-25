"""AI 工作台 API 测试"""
from django.contrib.auth.models import User
from django.test import TestCase
from rest_framework.test import APIClient
from myapp.models import AiConversation


class AiApiTest(TestCase):
    def setUp(self):
        self.u = User.objects.create_user(username='a', password='p')
        self.c = APIClient()
        self.c.force_authenticate(user=self.u)

    def test_conversation_crud(self):
        r = self.c.post('/api/ai/conversations', {'title': '会话'})
        self.assertEqual(r.status_code, 201)
        cid = r.json()['id']
        self.assertEqual(self.c.get('/api/ai/conversations').status_code, 200)
        r = self.c.put(f'/api/ai/conversations/{cid}', {'title': '新标题'}, format='json')
        self.assertEqual(r.json()['title'], '新标题')
        self.assertEqual(self.c.delete(f'/api/ai/conversations/{cid}').status_code, 204)

    def test_reports_download_blocks_traversal(self):
        r = self.c.get('/api/ai/reports/download/..%2F..%2Fetc%2Fpasswd')
        self.assertIn(r.status_code, (400, 404))

    def test_usage_summary(self):
        r = self.c.get('/api/ai/usage/summary')
        self.assertEqual(r.status_code, 200)
        self.assertIn('totals', r.json())

    def test_pending_approval(self):
        c = AiConversation.objects.create(user=self.u, title='c')
        from myapp.models import AiApproval
        AiApproval.objects.create(conversation=c, tool_name='push_feishu', description='推送速报')
        r = self.c.get(f'/api/ai/conversations/{c.id}/pending-approval')
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r.json()['tool_name'], 'push_feishu')
        # 无权用户读不到
        other = User.objects.create_user(username='b', password='p')
        self.c2 = APIClient()
        self.c2.force_authenticate(user=other)
        self.assertEqual(self.c2.get(f'/api/ai/conversations/{c.id}/pending-approval').status_code, 404)
