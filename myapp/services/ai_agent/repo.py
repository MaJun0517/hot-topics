"""AI 会话仓储 — Django ORM 版（仿招投标 conversation_repository，去审批）。"""
from __future__ import annotations

from django.db.models import Count, Sum
from django.utils import timezone
from langchain_core.messages import AIMessage, HumanMessage, SystemMessage, ToolMessage

from myapp.models import AiConversation, AiMessage, AiToolRun, AiUsage


def create_conversation(user_id: int, title: str | None = None) -> AiConversation:
    return AiConversation.objects.create(user_id=user_id, title=title or '新对话')


def list_conversations(user_id: int):
    return AiConversation.objects.filter(user_id=user_id)


def get_conversation(conversation_id: int, user_id: int) -> AiConversation | None:
    return AiConversation.objects.filter(pk=conversation_id, user_id=user_id).first()


def rename_conversation(conversation_id: int, user_id: int, title: str) -> AiConversation | None:
    c = get_conversation(conversation_id, user_id)
    if not c:
        return None
    c.title = title
    c.save(update_fields=['title', 'updated_at'])
    return c


def delete_conversation(conversation_id: int, user_id: int) -> bool:
    c = get_conversation(conversation_id, user_id)
    if not c:
        return False
    thread_id = str(c.pk)
    AiUsage.objects.filter(conversation_id=conversation_id).delete()
    AiToolRun.objects.filter(conversation_id=conversation_id).delete()
    AiMessage.objects.filter(conversation_id=conversation_id).delete()
    c.delete()
    return True  # 调用方用返回的 conversation_id 清理 checkpoint


def add_message(conversation_id: int, role: str, content: str = '', *,
                model: str = '', tool_calls=None, tool_results=None, extra=None) -> dict:
    m = AiMessage.objects.create(
        conversation_id=conversation_id, role=role, content=content, model=model,
        tool_calls=tool_calls or [], tool_results=tool_results or {}, extra=extra or {},
    )
    c = AiConversation.objects.filter(pk=conversation_id).first()
    if c:
        if role == 'user' and c.title in (None, '', '新对话'):
            c.title = content[:40] or '新对话'
        c.save(update_fields=['title', 'updated_at'])
    return {'id': m.pk, 'role': m.role, 'content': m.content, 'model': m.model,
            'tool_calls': m.tool_calls, 'tool_results': m.tool_results,
            'extra': m.extra, 'created_at': m.created_at}


def list_messages(conversation_id: int):
    return AiMessage.objects.filter(conversation_id=conversation_id).order_by('id')


def create_tool_run(conversation_id: int, tool_name: str, arguments) -> AiToolRun:
    return AiToolRun.objects.create(conversation_id=conversation_id, tool_name=tool_name,
                                    arguments=arguments or {}, status='running')


def finish_tool_run(run_id: int, *, result=None, error_message: str | None = None, latency_ms: int | None = None) -> None:
    AiToolRun.objects.filter(pk=run_id).update(
        result=result or {}, error_message=error_message or '',
        status='error' if error_message else 'success', latency_ms=latency_ms,
    )


def set_tool_run_message(run_id: int, message_id: int) -> None:
    AiToolRun.objects.filter(pk=run_id).update(message_id=message_id)


def find_successful_run(conversation_id: int, tool_name: str, arguments) -> AiToolRun | None:
    """查找同一 (会话, 工具, 参数[含 _tool_call_id]) 下已成功的运行。

    供 interrupt() 重放去重：mixed 批次里排在 confirm_write 之前的 read 工具在恢复时会
    重放节点，用它跳过已成功执行的工具，避免重复 AiToolRun/外部副作用（review IMPORTANT 6）。
    """
    return (AiToolRun.objects.filter(conversation_id=conversation_id, tool_name=tool_name,
                                    arguments=arguments, status='success')
            .order_by('-id').first())


def create_approval(conversation_id: int, tool_name: str, arguments, description: str) -> AiApproval:
    from myapp.models import AiApproval
    return AiApproval.objects.create(conversation_id=conversation_id, tool_name=tool_name,
                                     arguments=arguments or {}, description=description)


def get_pending_approval(conversation_id: int):
    from myapp.models import AiApproval
    return (AiApproval.objects.filter(conversation_id=conversation_id, status='pending')
            .order_by('-id').first())


def resolve_approval(approval_id: int, user_id: int, *, approved: bool, note: str | None = None):
    from django.utils import timezone as _tz
    from myapp.models import AiApproval
    a = (AiApproval.objects.filter(pk=approval_id, conversation__user_id=user_id, status='pending')
         .first())
    if not a:
        return None
    a.status = 'approved' if approved else 'rejected'
    a.resolution_note = note or ''
    a.resolved_at = _tz.now()
    a.save(update_fields=['status', 'resolution_note', 'resolved_at'])
    return a


def messages_to_langchain(messages):
    converted = []
    for row in messages:
        meta = row.extra or {}
        if row.role == 'user':
            converted.append(HumanMessage(content=row.content or ''))
        elif row.role == 'assistant':
            if row.tool_calls:
                normalized = [
                    {'name': t.get('name'), 'args': t.get('args') or t.get('arguments') or {},
                     'id': t.get('id') or f'call_{row.pk}_{i}', 'type': 'tool_call'}
                    for i, t in enumerate(row.tool_calls)
                ]
                converted.append(AIMessage(content=row.content or '', tool_calls=normalized))
            else:
                converted.append(AIMessage(content=row.content or ''))
        elif row.role == 'tool':
            converted.append(ToolMessage(content=row.content or '',
                                         tool_call_id=meta.get('tool_call_id') or f'call_{row.pk}',
                                         name=meta.get('tool_name')))
        elif row.role == 'system':
            converted.append(SystemMessage(content=row.content or ''))
    return converted


def create_token_usage(user_id=None, model='', conversation_id=None,
                       input_tokens=0, output_tokens=0, total_tokens=0, cache_read_tokens=0) -> AiUsage:
    """记录一次 LLM 用量（Task 12 将补充成本估算）。"""
    from myapp.models import AiUsage
    return AiUsage.objects.create(user_id=user_id, model=model, conversation_id=conversation_id,
                                  input_tokens=input_tokens, output_tokens=output_tokens,
                                  total_tokens=total_tokens, cache_read_tokens=cache_read_tokens)


def get_user_daily_usage(user_id: int) -> dict:
    """当日用量（北京时间零点切日）。"""
    from myapp.utils.helpers import beijing_day_start  # 本文件随任务提供；若未存在则内联计算
    today = timezone.make_aware(beijing_day_start(), timezone.UTC)
    token_total = (AiUsage.objects.filter(user_id=user_id, created_at__gte=today)
                   .aggregate(t=Sum('total_tokens'))['t'] or 0)
    request_count = (AiMessage.objects.filter(conversation__user_id=user_id, role='user', created_at__gte=today)
                     .count())
    return {'request_count': int(request_count), 'total_tokens': int(token_total)}
