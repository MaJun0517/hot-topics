"""飞书对话中继测试（mock agent 流与发送，不依赖 lark-cli/网络）。"""
import json
from unittest.mock import patch

from django.contrib.auth.models import User
from django.test import TestCase, override_settings

from myapp.models import AiConversation, AiMessage
from myapp.services.feishu_chat import (
    _get_or_create_conversation,
    _get_or_create_feishu_user,
    handle_message,
    is_duplicate,
    parse_event,
    run_agent_reply,
)

OPEN_ID = 'ou_testuser123'


def _sse(event: str, data: dict) -> str:
    return f'data: {json.dumps({"event": event, **data}, ensure_ascii=False)}\n\n'


def _evt_line(**overrides) -> str:
    base = {
        'type': 'im.message.receive_v1', 'message_id': 'om_abc', 'id': 'om_abc',
        'chat_id': 'oc_x', 'chat_type': 'p2p', 'sender_id': OPEN_ID,
        'sender_type': 'user', 'message_type': 'text',
        'content': '你好', 'create_time': '1724000000000',
    }
    base.update(overrides)
    return json.dumps(base, ensure_ascii=False)


class ParseEventTest(TestCase):
    def test_normal_text(self):
        evt = parse_event(_evt_line())
        self.assertEqual(evt['message_id'], 'om_abc')
        self.assertEqual(evt['sender_id'], OPEN_ID)
        self.assertEqual(evt['text'], '你好')

    def test_bot_echo_filtered(self):
        self.assertIsNone(parse_event(_evt_line(sender_type='bot')))

    def test_non_text_filtered(self):
        self.assertIsNone(parse_event(_evt_line(message_type='image')))
        self.assertIsNone(parse_event(_evt_line(message_type='interactive')))

    def test_group_filtered(self):
        self.assertIsNone(parse_event(_evt_line(chat_type='group')))

    def test_bad_json_and_empty(self):
        self.assertIsNone(parse_event('not json'))
        self.assertIsNone(parse_event(''))
        self.assertIsNone(parse_event(_evt_line(content='  ')))

    def test_duplicate(self):
        is_duplicate('om_dup1')  # 首次
        self.assertTrue(is_duplicate('om_dup1'))  # 重复
        self.assertFalse(is_duplicate('om_fresh'))


class MappingTest(TestCase):
    def test_same_open_id_reuses_user_and_conversation(self):
        u1 = _get_or_create_feishu_user(OPEN_ID)
        u2 = _get_or_create_feishu_user(OPEN_ID)
        self.assertEqual(u1.id, u2.id)
        self.assertEqual(u1.username, f'feishu_{OPEN_ID}')
        c1 = _get_or_create_conversation(u1.id)
        c2 = _get_or_create_conversation(u1.id)
        self.assertEqual(c1.id, c2.id)

    def test_different_open_ids_isolated(self):
        u1 = _get_or_create_feishu_user('ou_a')
        u2 = _get_or_create_feishu_user('ou_b')
        self.assertNotEqual(u1.id, u2.id)
        c1 = _get_or_create_conversation(u1.id)
        c2 = _get_or_create_conversation(u2.id)
        self.assertNotEqual(c1.id, c2.id)


@override_settings(FEISHU_CHAT_MODEL='fast', FEISHU_CHAT_WRITE_POLICY='reject')
class RunAgentReplyTest(TestCase):
    def setUp(self):
        self.u = _get_or_create_feishu_user(OPEN_ID)
        self.c = _get_or_create_conversation(self.u.id)

    def test_delta_concatenation(self):
        gen = iter([_sse('assistant_delta', {'delta': '今天'}),
                    _sse('assistant_delta', {'delta': '最热是…'}),
                    _sse('done', {'usage': {}})])
        with patch('myapp.services.feishu_chat.stream_chat_sync', return_value=gen):
            reply = run_agent_reply(self.c.id, self.u.id, 'hi')
        self.assertEqual(reply, '今天最热是…')

    @override_settings(FEISHU_CHAT_WRITE_POLICY='reject')
    def test_approval_auto_rejected_and_continues(self):
        # 第一段：流到审批即止；第二段（拒绝续跑）：出最终文本
        gen1 = iter([_sse('assistant_delta', {'delta': '需要先'}),
                     _sse('approval_required', {'approval_id': 7, 'tool_name': 'trigger_refresh'})])
        gen2 = iter([_sse('assistant_delta', {'delta': '操作已被拒绝。'}),
                     _sse('done', {})])
        with patch('myapp.services.feishu_chat.stream_chat_sync', return_value=gen1), \
             patch('myapp.services.feishu_chat.stream_approval_resolve_sync',
                   return_value=gen2) as mock_resolve:
            reply = run_agent_reply(self.c.id, self.u.id, '帮我采集')
        mock_resolve.assert_called_once_with(self.c.id, self.u.id, 7, False)
        self.assertEqual(reply, '需要先操作已被拒绝。')

    def test_empty_reply_falls_back_to_db(self):
        gen = iter([_sse('done', {})])
        AiMessage.objects.create(conversation_id=self.c.id, role='assistant', content='DB 兜底回复')
        with patch('myapp.services.feishu_chat.stream_chat_sync', return_value=gen):
            reply = run_agent_reply(self.c.id, self.u.id, 'hi')
        self.assertEqual(reply, 'DB 兜底回复')

    def test_error_event_yields_message(self):
        # error 且无 delta、无 DB 兜底 → 返回错误文案（异常路径）
        with patch('myapp.services.feishu_chat.stream_chat_sync',
                   side_effect=RuntimeError('boom')):
            reply = run_agent_reply(self.c.id, self.u.id, 'hi')
        self.assertIn('boom', reply)


@override_settings(FEISHU_CHAT_MODEL='fast', FEISHU_CHAT_WRITE_POLICY='reject')
class HandleMessageTest(TestCase):
    @patch('myapp.services.feishu.send_text', return_value=(True, 'ok', 'om_r'))
    @patch('myapp.services.feishu_chat.run_agent_reply', return_value='这是回复')
    def test_handle_message_sends_reply(self, mock_reply, mock_send):
        handle_message(parse_event(_evt_line()))
        mock_send.assert_called_once()
        args = mock_send.call_args[0]
        self.assertEqual(args[0], OPEN_ID)  # 回发给发送者
        self.assertEqual(args[1], '这是回复')
        # 消息与回复均落库（agent 侧由 mock 接管，user 消息实际由 stream_chat_sync 写入；
        # 这里只验证会话与用户已建）
        self.assertTrue(User.objects.filter(username=f'feishu_{OPEN_ID}').exists())
        self.assertTrue(AiConversation.objects.filter(user__username=f'feishu_{OPEN_ID}').exists())
