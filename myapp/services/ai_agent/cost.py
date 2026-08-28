"""AI 成本估算 — 扁平价（元/百万 tokens），含缓存命中价。

按 DeepSeek 官方价目：配置里的单价即「空闲时段」价；高峰时段（北京时间
周一至周五 9:00-12:00、14:00-18:00）为 2x。estimate_cost 按调用时刻（或
传入 when 的用量记录时刻）自动换算。
"""
from __future__ import annotations

import zoneinfo
from datetime import datetime, time as dtime

from django.conf import settings

_BJ = zoneinfo.ZoneInfo('Asia/Shanghai')
# 高峰时段：北京时间周一至周五 9:00-12:00、14:00-18:00（其余为空闲时段）
_PEAK_SLOTS = [(dtime(9, 0), dtime(12, 0)), (dtime(14, 0), dtime(18, 0))]
_PEAK_WEEKDAYS = frozenset({0, 1, 2, 3, 4})  # 周一到周五


def _to_bj(when: datetime | None) -> datetime:
    now = when or datetime.now(_BJ)
    if now.tzinfo is None:
        # 朴素时间按 UTC 处理（Django timezone.now() 返回 aware UTC；兜底）
        now = now.replace(tzinfo=zoneinfo.ZoneInfo('UTC'))
    return now.astimezone(_BJ)


def _price_multiplier(when: datetime | None = None) -> float:
    """高峰 2x / 空闲 1x。"""
    bj = _to_bj(when)
    if bj.weekday() not in _PEAK_WEEKDAYS:
        return 1.0
    t = bj.time()
    for start, end in _PEAK_SLOTS:
        if start <= t < end:
            return 2.0
    return 1.0


def _price(model: str, key: str) -> float:
    table = settings.AI_MODEL_COST_JSON or {}
    entry = table.get(model) or {}
    if key in entry:
        return float(entry[key])
    # 兜底：按 fast/reason 档位取基础价（空闲时段）
    if model == settings.DEEPSEEK_REASON_MODEL:
        return {'input_per_m': 4.5, 'output_per_m': 13.5, 'cache_read_per_m': 0.15}.get(key, 0)
    return {'input_per_m': 1.5, 'output_per_m': 4.5, 'cache_read_per_m': 0.05}.get(key, 0)


def estimate_cost(model: str, input_tokens: int, output_tokens: int,
                  cache_read_tokens: int, when: datetime | None = None) -> float:
    base = (input_tokens / 1e6 * _price(model, 'input_per_m')
            + output_tokens / 1e6 * _price(model, 'output_per_m')
            + cache_read_tokens / 1e6 * _price(model, 'cache_read_per_m'))
    return base * _price_multiplier(when)
