"""AI 成本估算 — 扁平价（元/百万 tokens），含缓存命中价。"""
from __future__ import annotations

from django.conf import settings


def _price(model: str, key: str) -> float:
    table = settings.AI_MODEL_COST_JSON or {}
    entry = table.get(model) or {}
    if key in entry:
        return float(entry[key])
    # 兜底：按 fast/reason 档位取基础价
    if model == settings.DEEPSEEK_REASON_MODEL:
        return {'input_per_m': 4.5, 'output_per_m': 13.5, 'cache_read_per_m': 0.15}.get(key, 0)
    return {'input_per_m': 1.5, 'output_per_m': 4.5, 'cache_read_per_m': 0.05}.get(key, 0)


def estimate_cost(model: str, input_tokens: int, output_tokens: int, cache_read_tokens: int) -> float:
    return (input_tokens / 1e6 * _price(model, 'input_per_m')
            + output_tokens / 1e6 * _price(model, 'output_per_m')
            + cache_read_tokens / 1e6 * _price(model, 'cache_read_per_m'))
