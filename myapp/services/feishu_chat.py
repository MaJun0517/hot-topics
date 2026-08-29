"""飞书 bot ↔ AI 工作台对话中继核心。

接收（lark-cli event consume 子进程 NDJSON）→ 会话映射（open_id→User→AiConversation）
→ 进程内跑 agent（stream_chat_sync，写工具按策略自动拒绝/批准）→ 直连 OpenAPI 回发。

长驻进程注意：每轮 agent 结束后 close_all() 清线程池 ORM 连接（stream_chat_sync 内部
线程跑 asyncio + to_thread ORM，连接不自动回收）。
"""
from __future__ import annotations

import json
import logging
from collections import OrderedDict

from django.conf import settings
from django.contrib.auth.models import User
from django.db import connections

from myapp.models import AiConversation, AiMessage
from myapp.services.ai_agent.repo import create_conversation
from myapp.services.ai_agent.streaming import stream_chat_sync, stream_approval_resolve_sync

log = logging.getLogger(__name__)

# 有界去重：最近 N 条 message_id（lark-cli 可能重复投递）
_SEEN_LIMIT = 500
_seen: OrderedDict = OrderedDict()


def parse_event(line: str) -> dict | None:
    """解析 event consume 的一行 NDJSON；不符合中继条件的返回 None。

    过滤：非用户发送（bot 回声）/ 非文本消息 / 群聊消息（首版只支持私聊）。
    """
    line = (line or '').strip()
    if not line:
        return None
    try:
        evt = json.loads(line)
    except ValueError:
        return None
    if evt.get('type') != 'im.message.receive_v1':
        return None
    if evt.get('sender_type') != 'user':  # bot 自己发的消息，防回声循环
        return None
    if evt.get('message_type') not in ('text', 'post'):  # content 已是预渲染文本
        return None
    if evt.get('chat_type') != 'p2p':
        return None
    sender_id = evt.get('sender_id') or ''
    message_id = evt.get('message_id') or evt.get('id') or ''
    content = (evt.get('content') or '').strip()
    if not sender_id or not message_id or not content:
        return None
    return {'message_id': message_id, 'sender_id': sender_id, 'text': content}


def is_duplicate(message_id: str) -> bool:
    """有界去重：见过的 message_id 返回 True。"""
    if message_id in _seen:
        return True
    _seen[message_id] = True
    if len(_seen) > _SEEN_LIMIT:
        _seen.popitem(last=False)
    return False


def _get_or_create_feishu_user(open_id: str) -> User:
    """每个飞书 open_id 一个 Django User（仿 views._anonymous_user 的 guest 建号模式）。"""
    u, _ = User.objects.get_or_create(
        username=f'feishu_{open_id}',
        defaults={'first_name': '飞书用户', 'is_active': True},
    )
    return u


def _get_or_create_conversation(uid: int) -> AiConversation:
    """一人一会话：取最新，无则新建（多轮上下文由 checkpoint 自动延续）。"""
    c = AiConversation.objects.filter(user_id=uid).order_by('-updated_at').first()
    if c is None:
        c = create_conversation(uid, title='飞书对话')
    return c


def _consume(gen) -> tuple[list[dict], str]:
    """消费 SSE 生成器 → (事件列表, assistant_delta 拼接文本)。"""
    events: list[dict] = []
    parts: list[str] = []
    for item in gen:
        if not item.startswith('data: '):
            continue
        try:
            ev = json.loads(item[len('data: '):].strip())
        except ValueError:
            continue
        events.append(ev)
        if ev.get('event') == 'assistant_delta':
            parts.append(ev.get('delta') or '')
        elif ev.get('event') == 'done':
            break
    return events, ''.join(parts)


def run_agent_reply(conversation_id: int, uid: int, message: str, model: str = '') -> str:
    """跑一轮 agent（含审批自动处理），返回最终回复文本。

    done 事件不带文本，assistant_delta 拼接为准；为空时兜底查最后一条非空 assistant。
    confirm_write 工具按 FEISHU_CHAT_WRITE_POLICY 自动拒绝/批准并续跑
    （飞书无审批 UI；续跑中再遇审批同策略处理，防死循环）。
    """
    model = model or settings.FEISHU_CHAT_MODEL
    policy_approve = settings.FEISHU_CHAT_WRITE_POLICY == 'approve'
    try:
        events, text = _consume(stream_chat_sync(conversation_id, uid, message, model))
        # 审批自动处理并续跑（最多 5 轮防死循环）
        for _ in range(5):
            approval = next((e for e in events if e.get('event') == 'approval_required'), None)
            if approval is None:
                break
            approval_id = approval.get('approval_id')
            if not approval_id:
                break
            events, more = _consume(
                stream_approval_resolve_sync(conversation_id, uid, approval_id, policy_approve))
            text += more
        if not text.strip():
            m = (AiMessage.objects.filter(conversation_id=conversation_id, role='assistant')
                 .exclude(content='').order_by('-id').first())
            text = m.content if m else ''
        return text.strip()
    except Exception as e:  # noqa: BLE001 — 单条消息失败不拖垮中继
        log.exception('run_agent_reply 失败 conv=%s', conversation_id)
        return f'处理消息时出错：{e}'


def close_db_connections() -> None:
    """长驻进程每轮消息处理后清理线程池 ORM 连接（stream_chat_sync 内部线程
    经 to_thread 用 ORM，连接不自动回收；测试/短命脚本无需调用）。"""
    connections.close_all()


def handle_message(evt: dict, model: str = '') -> None:
    """单条飞书消息的完整处理：会话映射 → agent → 回发。异常自行兜底。"""
    sender_id = evt['sender_id']
    try:
        user = _get_or_create_feishu_user(sender_id)
        conv = _get_or_create_conversation(user.id)
        reply = run_agent_reply(conv.id, user.id, evt['text'], model)
        if not reply:
            reply = '（AI 未返回内容，请稍后再试）'
        from myapp.services.feishu import send_text
        ok, msg, _mid = send_text(sender_id, reply)
        if not ok:
            log.warning('回发失败 sender=%s: %s', sender_id, msg)
    except Exception:  # noqa: BLE001
        log.exception('handle_message 失败 sender=%s', sender_id)
