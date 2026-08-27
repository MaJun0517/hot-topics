"""统一 LLM 入口 — 供 AI 分析与新闻漏斗共用（DeepSeek 单链路）。

替代旧 `ai.py` 的 `call_llm_sync`（走 `AI_LLM_*` 双配置）。一次性同步调用，
任何失败返回 None，由调用方负责降级（规则兜底 / 启发式）。
"""
from __future__ import annotations

import logging

from django.conf import settings
from langchain_core.messages import HumanMessage, SystemMessage

from myapp.services.ai_agent.deepseek import get_fast_llm

logger = logging.getLogger(__name__)


def llm_available() -> bool:
    """LLM 是否可用（DeepSeek API Key 已配置）。"""
    return bool(settings.DEEPSEEK_API_KEY)


def invoke_sync(system_prompt: str | None, prompt: str) -> str | None:
    """一次性同步调用 fast LLM，返回纯文本；失败/未启用返回 None。"""
    if not llm_available():
        return None
    try:
        messages: list = []
        if system_prompt:
            messages.append(SystemMessage(content=system_prompt))
        messages.append(HumanMessage(content=prompt))
        resp = get_fast_llm().invoke(messages)
        text = (resp.content or '').strip()
        return text or None
    except Exception as exc:  # noqa: BLE001 — 调用方负责降级
        logger.warning('LLM invoke_sync failed: %s', exc)
        return None
