"""DeepSeek LLM 封装 — fast/reason 两档，模型名兼容旧别名。"""
from __future__ import annotations

from functools import lru_cache

from django.conf import settings
from langchain_openai import ChatOpenAI

_MODEL_ALIASES = {'deepseek-chat': 'deepseek-v4-flash', 'deepseek-reasoner': 'deepseek-v4-pro'}


def normalize_model_name(model: str) -> str:
    return _MODEL_ALIASES.get(model, model)


def _chat_openai(model: str, temperature: float) -> ChatOpenAI:
    # openai>=3 在构造时拒绝空 api_key（旧版延迟到请求时才报错）；无 key 时用占位符让
    # 构造成功，真正的鉴权失败仍会在实际调用时暴露。
    api_key = settings.DEEPSEEK_API_KEY or 'not-needed'
    return ChatOpenAI(
        model=normalize_model_name(model),
        api_key=api_key,
        base_url=settings.DEEPSEEK_BASE_URL,
        temperature=temperature,
        timeout=settings.DEEPSEEK_TIMEOUT_SECONDS,
        max_retries=2,
        streaming=True,
    )


@lru_cache()
def get_fast_llm() -> ChatOpenAI:
    return _chat_openai(settings.DEEPSEEK_FAST_MODEL, settings.DEEPSEEK_TEMPERATURE)


@lru_cache()
def get_reason_llm() -> ChatOpenAI:
    return _chat_openai(settings.DEEPSEEK_REASON_MODEL, max(settings.DEEPSEEK_TEMPERATURE, 0.1))
