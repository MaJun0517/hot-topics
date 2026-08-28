"""SSE 流式 — Django StreamingHttpResponse + 队列线程驱动异步 agent。

设计：`stream_chat_sync` 是同步生成器；内部起线程跑 `asyncio.run(_run_agent_turn)`，
把 SSE 字符串推入 queue，生成器逐个 yield。LangGraph `astream` 的 event 由回调转 SSE。
"""
from __future__ import annotations

import asyncio
import json
import queue
import selectors
import sys
import threading
from datetime import datetime

from langchain_core.messages import AIMessage, AIMessageChunk, HumanMessage, ToolMessage

from myapp.models import AiConversation
from myapp.services.ai_agent.agent_graph import (
    close_loop_graph, get_agent_graph, _default_state, _run_sync,
)
from myapp.services.ai_agent.cost import estimate_cost
from myapp.services.ai_agent.repo import add_message, create_token_usage, get_pending_approval


# 停止生成标记：conversation_id -> bool。进程内单机（与 _loop_graphs 同模式），
# 由 /api/ai/conversations/<id>/cancel/ 置位，astream 循环每 chunk 检查后即弹走。
_cancel_flags: dict[int, bool] = {}


def request_cancel(conversation_id: int) -> None:
    _cancel_flags[int(conversation_id)] = True


def is_cancelled(conversation_id: int) -> bool:
    """非消费式取消检查（供工具执行前门控）；消费仍由 astream 循环的 pop 负责。"""
    return bool(_cancel_flags.get(int(conversation_id), False))


def _sse(event: str, data: dict) -> str:
    def _json_default(v):
        # 工具结果里可能带 datetime（如 last_collected_at/first_seen_at），转 ISO 串
        if isinstance(v, datetime):
            return v.isoformat()
        return str(v)
    return f'data: {json.dumps({"event": event, **data}, ensure_ascii=False, default=_json_default)}\n\n'


def _get_conversation_model(conversation_id: int) -> str:
    """读取会话的模型档位（同步函数，供 _run_sync 调用）。"""
    return (AiConversation.objects.filter(pk=conversation_id)
            .values_list('model', flat=True).first()) or 'fast'


def _done_event(message_id: int | None, model: str, chunk: dict) -> str:
    """构造 done 事件：携带本轮用量 / 工具轮次 / 估算成本，喂给前端统计行。"""
    usage = chunk.get('token_usage') or {}
    input_tokens = usage.get('input_tokens', 0)
    output_tokens = usage.get('output_tokens', 0)
    cache_read = usage.get('cache_read_tokens', 0)
    return _sse('done', {
        'message_id': message_id,
        'model': model,
        'usage': {
            'input_tokens': input_tokens,
            'output_tokens': output_tokens,
            'total_tokens': usage.get('total_tokens', 0),
            'cache_read_tokens': cache_read,
        },
        'tool_rounds': chunk.get('tool_rounds', 0),
        'cost': round(estimate_cost(model, input_tokens, output_tokens, cache_read), 4),
    })


def _run_async(coro):
    """在 SelectorEventLoop 上运行协程。

    Windows 上 asyncio.run() 默认用 ProactorEventLoop，psycopg 的 async 模式不兼容
    Proactor（真实服务器冒烟暴露：'Psycopg cannot use the ProactorEventLoop'）。
    其它平台 SelectorEventLoop 本就是默认，无副作用。
    """
    if sys.platform == 'win32':
        asyncio.run(coro, loop_factory=lambda: asyncio.SelectorEventLoop(selectors.SelectSelector()))
    else:
        asyncio.run(coro)


async def _run_agent_turn(conversation_id: int, user_id: int, message: str, model: str, q: queue.Queue):
    """异步跑一轮 agent，事件转 SSE 字符串入队。

    confirm_write 工具触发 interrupt() 时，langgraph 1.x 不会抛 GraphInterrupt，
    而是在 `stream_mode='values'` 的 chunk 里以状态键 `__interrupt__`（langgraph.types.
    Interrupt 元组）透出。这里捕获后发 approval_required 事件并停止（不发 done）；
    前端批准/拒绝后由 `stream_approval_resolve` 续跑。
    """
    try:
        # 若会话已有未处理的 confirm_write 审批，先让用户处理再继续：否则 checkpoint 里
        # 悬空的 tool_call 会喂给 DeepSeek 触发 400（'insufficient tool messages'）。
        pending = await _run_sync(get_pending_approval, conversation_id)
        if pending is not None:
            q.put(_sse('error', {'message':
                f'会话有未处理的审批（{pending.tool_name}，id={pending.id}），请先在对话中批准或拒绝后再继续。'}))
            return
        _cancel_flags.pop(conversation_id, None)  # 清残留取消标记
        saved = await _run_sync(add_message, conversation_id, 'user', message)
        graph = await get_agent_graph()
        state = _default_state(conversation_id, user_id)
        state['model'] = model
        # 只把本轮新用户消息作为图输入；历史由 checkpoint（thread_id）提供，
        # 经 add_messages reducer 追加，避免多轮后 id-less 重建导致消息重复
        # （见 review CRITICAL 1）。
        state['messages'] = [HumanMessage(content=message, id=f'user_msg_{conversation_id}_{saved["id"]}')]
        config = {'configurable': {'thread_id': str(conversation_id)}}
        interrupted = None
        cancelled = False
        seen: set = set()
        last_values = None
        # token 级流式：messages 模式发逐 token 的 assistant_delta；values 模式保留
        # 中断/工具事件/取消/用量逻辑，并标记每一步文本结束（step_end）。
        async for mode, chunk in graph.astream(state, config=config, stream_mode=['messages', 'values']):
            if mode == 'messages':
                msg, _meta = chunk
                # 仅 AIMessageChunk 是 LLM 文本 token；ToolMessage 等工具结果不作为流式文本
                if isinstance(msg, AIMessageChunk) and isinstance(msg.content, str) and msg.content:
                    q.put(_sse('assistant_delta', {'delta': msg.content, 'message_id': None}))
                continue
            last_values = chunk
            interrupted = chunk.get('__interrupt__') or interrupted
            msgs = chunk.get('messages') or []
            last = msgs[-1] if msgs else None
            if isinstance(last, AIMessage) and last.content:
                # 该步 LLM 文本已全部 token 流式发出，标记步结束（前端补全当前气泡）
                q.put(_sse('step_end', {}))
            for tool_detail in _collect_tool_events(chunk, seen):
                q.put(_sse('tool', tool_detail))
            if _cancel_flags.pop(conversation_id, False):
                # 停止生成：当前 LLM 步骤完成后中断，发 cancelled 且不发 done
                cancelled = True
                break
        if interrupted:
            for payload in interrupted:
                q.put(_sse('approval_required', payload.value))
        elif cancelled:
            q.put(_sse('cancelled', {'message': '已停止生成'}))
        else:
            q.put(_done_event(saved['id'], model, last_values))
        usage = (last_values or {}).get('token_usage') or {}
        await _run_sync(create_token_usage, user_id=user_id, model=model,
                        conversation_id=conversation_id,
                        input_tokens=usage.get('input_tokens', 0),
                        output_tokens=usage.get('output_tokens', 0),
                        total_tokens=usage.get('total_tokens', 0),
                        cache_read_tokens=usage.get('cache_read_tokens', 0))
    except Exception as exc:
        q.put(_sse('error', {'message': str(exc)}))
    finally:
        await close_loop_graph()
        q.put(None)


async def _resume_approval(conversation_id: int, user_id: int, approval_id: int, approve: bool, q: queue.Queue):
    """批准/拒绝后以 Command(resume=...) 续跑被 interrupt 的图。

    续跑中若再次触发 confirm_write（新一轮 interrupt），同样发 approval_required 并停止，
    而不是误发 done。done 的 model 从会话记录读取（不再硬编码 'fast'）。
    """
    from langgraph.types import Command
    from myapp.services.ai_agent.repo import resolve_approval
    try:
        resolved = await _run_sync(resolve_approval, approval_id, user_id, approved=approve)
        if not resolved:
            q.put(_sse('error', {'message': '审批不存在或已处理'}))
            return
        _cancel_flags.pop(conversation_id, None)  # 清残留取消标记
        graph = await get_agent_graph()
        config = {'configurable': {'thread_id': str(conversation_id)}}
        cmd = Command(resume={'approved': approve, 'note': '用户操作'})
        interrupted = None
        cancelled = False
        seen: set = set()
        last_values = None
        async for mode, chunk in graph.astream(cmd, config=config, stream_mode=['messages', 'values']):
            if mode == 'messages':
                msg, _meta = chunk
                # 仅 AIMessageChunk 是 LLM 文本 token；ToolMessage 等工具结果不作为流式文本
                if isinstance(msg, AIMessageChunk) and isinstance(msg.content, str) and msg.content:
                    q.put(_sse('assistant_delta', {'delta': msg.content, 'message_id': None}))
                continue
            last_values = chunk
            interrupted = chunk.get('__interrupt__') or interrupted
            msgs = chunk.get('messages') or []
            last = msgs[-1] if msgs else None
            if isinstance(last, AIMessage) and last.content:
                q.put(_sse('step_end', {}))
            for tool_detail in _collect_tool_events(chunk, seen):
                q.put(_sse('tool', tool_detail))
            if _cancel_flags.pop(conversation_id, False):
                cancelled = True
                break
        if interrupted:
            for payload in interrupted:
                q.put(_sse('approval_required', payload.value))
        elif cancelled:
            q.put(_sse('cancelled', {'message': '已停止生成'}))
        else:
            model = await _run_sync(_get_conversation_model, conversation_id)
            q.put(_done_event(None, model, last_values))
    except Exception as exc:
        q.put(_sse('error', {'message': str(exc)}))
    finally:
        await close_loop_graph()
        q.put(None)


def stream_approval_resolve_sync(conversation_id: int, user_id: int, approval_id: int, approve: bool):
    """批准/拒绝的同步 SSE 生成器（类 stream_chat_sync）。"""
    q: queue.Queue = queue.Queue()
    def _runner():
        _run_async(_resume_approval(conversation_id, user_id, approval_id, approve, q))
    threading.Thread(target=_runner, daemon=True).start()
    while True:
        item = q.get()
        if item is None:
            break
        yield item


def _collect_tool_events(chunk: dict, seen: set) -> list[dict]:
    """从 agent 输出中提取工具事件（含 chart/report 富内容）。

    stream_mode='values' 每步都产出完整状态快照，同一 ToolMessage（含 artifact）会在
    后续每个 chunk 里重复出现；用 seen（按 tool_call_id）保证每个工件只发一次。
    """
    events = []
    msgs = chunk.get('messages') or []
    for m in msgs:
        artifact = getattr(m, 'artifact', None)
        if not isinstance(artifact, dict):
            continue
        tool_call_id = getattr(m, 'tool_call_id', None) or f'msg_{id(m)}'
        if tool_call_id in seen:
            continue
        seen.add(tool_call_id)
        if 'tool' in artifact:
            events.append({'tool_name': artifact['tool'].get('name'),
                           'arguments': artifact['tool'].get('arguments'),
                           'result': artifact['tool'].get('result'),
                           'latency_ms': artifact['tool'].get('latency_ms'),
                           'status': artifact['tool'].get('status')})
        if 'chart' in artifact:
            events.append({'chart': artifact['chart']})
        if 'report' in artifact:
            events.append({'report': artifact['report']})
    return events


def stream_chat_sync(conversation_id: int, user_id: int, message: str, model: str):
    """同步 SSE 生成器：Django StreamingHttpResponse 直接消费。"""
    q: queue.Queue = queue.Queue()
    def _runner():
        _run_async(_run_agent_turn(conversation_id, user_id, message, model, q))
    t = threading.Thread(target=_runner, daemon=True)
    t.start()
    while True:
        item = q.get()
        if item is None:
            break
        yield item
