"""AI 图表工具 — 对话内生成 ECharts JSON（严格校验防注入）。"""
from __future__ import annotations

import json
import logging

from django.conf import settings

logger = logging.getLogger(__name__)

_ALLOWED_SERIES = {'line', 'bar', 'pie', 'scatter', 'radar', 'effectScatter'}
_FUNC_KEYS = ('formatter', 'renderItem', 'onClick')
_MAX_OPTION_BYTES = 60 * 1024
_MAX_ARRAY_ITEMS = 500


def _is_func_value(value) -> bool:
    """函数类值：callable，或含 function / => 的字符串。"""
    if callable(value):
        return True
    if isinstance(value, str):
        s = value.strip()
        return 'function' in s or '=>' in s
    return False


def _has_func_value(node) -> bool:
    """递归检测整个 option 是否存在函数类字段值（含 tooltip/axisPointer 等结构 dict 下的叶子）。"""
    if isinstance(node, dict):
        for k, v in node.items():
            if k in _FUNC_KEYS and _is_func_value(v):
                return True
            if isinstance(v, (dict, list)) and _has_func_value(v):
                return True
    elif isinstance(node, list):
        for item in node:
            if isinstance(item, (dict, list)) and _has_func_value(item):
                return True
    return False


def validate_echarts_option(option) -> bool:
    if not isinstance(option, dict):
        return False
    try:
        raw = json.dumps(option, ensure_ascii=False)
    except (TypeError, ValueError):
        return False
    if len(raw.encode('utf-8')) > _MAX_OPTION_BYTES:
        return False
    for series in option.get('series') or []:
        if not isinstance(series, dict) or series.get('type') not in _ALLOWED_SERIES:
            return False
        if isinstance(series.get('data'), list) and len(series['data']) > _MAX_ARRAY_ITEMS:
            return False
    if _has_func_value(option):
        return False
    return True


def generate_chart(prompt: str) -> dict:
    """用 fast 模型组织 ECharts option；失败给简单兜底柱状图。"""
    from myapp.services.ai_agent.deepseek import get_fast_llm
    from myapp.services.trends import trend_overview
    ctx = json.dumps(trend_overview(), ensure_ascii=False)[:3000]
    instruction = (
        f'根据当前热点数据生成 ECharts option（仅 JSON，无注释）：\n数据上下文:\n{ctx}\n'
        f'用户想看的图表: {prompt}\n要求: 输出 {"{"} "title": "...", "series": [{"{"}"type": "bar"|"line"|"pie", ...{"}"}] {"}"}'
    )
    try:
        if not settings.DEEPSEEK_API_KEY:
            raise RuntimeError('DEEPSEEK_API_KEY 未配置，跳过 LLM 图表生成')
        resp = get_fast_llm().invoke(instruction)
        text = resp.content.strip()
        # 剥离可能的外层 markdown 代码块
        if '```' in text:
            text = text.split('```')[1].strip().lstrip('json')
        option = json.loads(text)
        if not validate_echarts_option(option):
            raise ValueError('图表 option 未通过安全校验')
    except Exception:
        logger.warning('LLM 图表生成失败，使用兜底柱状图')
        option = {'title': {'text': '热度 Top 话题'},
                  'xAxis': {'type': 'category', 'data': ['暂无']},
                  'series': [{'type': 'bar', 'data': [0]}]}
    title = (option.get('title') or {}).get('text') or '数据图表'
    stype = (option.get('series') or [{}])[0].get('type') or 'bar'
    # chart_summary 非下划线前缀 → 留在给 LLM 的 result 里（_chart 单独作为富内容 artifact）
    return {'_chart': {'title': title, 'type': stype, 'option': option},
            'chart_summary': f'已生成图表「{title}」（{stype} 图），chart 事件已推送'}
