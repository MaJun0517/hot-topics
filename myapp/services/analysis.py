"""AI 分析模块 — 手动触发 + 新鲜度缓存。

产出四块内容（全 JSON 可序列化）：
  ① 趋势解读 trend_insight   — 拆「热点」+「新闻」两段：热点按平台分类并整合，新闻直接整合；
                               一次 DeepSeek 调用，失败规则兜底（永不空白）
  ② 关键词云 keywords         — jieba 加权词频 [{name, value}]（过滤纯数字与停用词）
  ③ 情感分布 sentiment        — {positive, neutral, negative} 计数
  ④ 上升话题 rising_topics    — 复用 ai_agent.tools.get_rising_topics

复用 AI 工作台纯函数工具（query_hot_topics / get_rising_topics / get_fast_llm），
统一 DeepSeek 链路；文章级 ai_keywords/ai_sentiment 回写保住既有消费方
（/api/articles/ 关键词 chip、export_report、trend_overview 回退数据）。
"""
from __future__ import annotations

import json
import logging
import re

import jieba.analyse
from django.conf import settings
from django.db import transaction
from django.utils import timezone

from myapp.models import HotArticle, NewsItem, TrendAnalysis
from myapp.services.ai import STOP_WORDS, analyze_sentiment, extract_keywords
from myapp.services.ai_agent.deepseek import get_fast_llm
from myapp.services.ai_agent.llm import invoke_sync
from myapp.services.ai_agent.tools import get_rising_topics, query_hot_topics

logger = logging.getLogger(__name__)

ANALYSIS_TOP_N = 40            # 热榜数据底座 Top N（词云/情感/上升话题都基于它）
KEYWORD_CLOUD_TOPK = 24        # 词云数量
RISING_TOP_N = 10              # 上升话题数量
PER_PLATFORM_TOP_N = 20        # 趋势解读：每平台取几条标题喂 LLM（按热度取高）
NEWS_INSIGHT_TOP_N = 10        # 趋势解读：取几条新闻喂 LLM
INSIGHT_SYSTEM = (
    '你是一个中文热点趋势分析助手，输出简洁专业。热点先给一段跨平台整合总览，'
    '再按平台各给 2-3 句较详细的总结；新闻直接整合成一段。只输出 JSON，不要其它文字。'
)


def run_analysis(platform: str | None = None, dry_run: bool = False) -> dict:
    """执行一次完整分析，返回可序列化 payload。

    - 数据底座：query_hot_topics(platform, page_size=ANALYSIS_TOP_N, sort='-heat_score')
    - 逐篇情感 + 关键词（一次循环，供计数与回写复用）
    - 趋势解读：一次 DeepSeek 调用（热点按平台 + 新闻两段），失败/未配置 → 规则兜底
    - 非 dry_run 时回写文章级 ai_keywords/ai_sentiment/ai_analyzed_at
    """
    items = query_hot_topics(platform=platform, page_size=ANALYSIS_TOP_N,
                             sort='-heat_score')['items']
    generated_at = timezone.now()

    rows: list[dict] = []
    sentiment = {'positive': 0, 'neutral': 0, 'negative': 0}
    for it in items:
        s = analyze_sentiment(it.get('title', ''), it.get('summary', ''))
        sentiment[s] = sentiment.get(s, 0) + 1
        rows.append({
            'id': it.get('id'),
            'title': it.get('title', ''),
            'summary': it.get('summary', ''),
            'platform': it.get('platform'),
            'heat': it.get('heat', 0),
            'sentiment': s,
            'keywords': extract_keywords(it.get('title', ''), it.get('summary', ''), topk=5),
        })

    # 趋势解读的热点块：每平台各取 Top N（避免全局 Top40 被高热度平台挤掉低热度平台）
    hot_by_platform = _load_hot_by_platform(platform=platform, per_platform=PER_PLATFORM_TOP_N)
    news_rows = _load_news_rows(NEWS_INSIGHT_TOP_N)
    payload = {
        'generated_at': generated_at.isoformat(),
        'analyzed_count': len(rows),
        'trend_insight': _generate_trend_insight(hot_by_platform, news_rows),
        'keywords': _build_keyword_cloud(rows, topk=KEYWORD_CLOUD_TOPK),
        'sentiment': sentiment,
        'rising_topics': get_rising_topics(top_n=RISING_TOP_N)['items'],
    }

    if not dry_run:
        _write_article_fields(rows, generated_at)
    return payload


def save_snapshot(payload: dict) -> TrendAnalysis:
    """落库快照：恒保留最新 1 条。"""
    with transaction.atomic():
        created = TrendAnalysis.objects.create(
            generated_at=payload['generated_at'], payload=payload,
        )
        TrendAnalysis.objects.exclude(pk=created.pk).delete()
    return created


# ---- ① 趋势解读（热点按平台 + 新闻两段）----

def _load_hot_by_platform(platform: str | None = None,
                          per_platform: int = PER_PLATFORM_TOP_N) -> dict[str, list[dict]]:
    """每平台 Top N 热榜（保证各平台都进趋势解读，不被高热度平台挤掉）。

    按热度取高；**排除置顶项**（如抖音置顶 banner 无热度值 heat=0，不算高热度）。
    """
    from myapp.models import Platform
    qs = Platform.objects.filter(is_active=True, category='hot')
    if platform:
        qs = qs.filter(slug=platform)
    result: dict[str, list[dict]] = {}
    for p in qs:
        arts = (
            HotArticle.objects.filter(platform=p)
            .exclude(is_pinned=True)  # 置顶项无热度，不进热度前 N
            .order_by('-heat_score')[:per_platform]
        )
        result[p.name] = [{'title': a.title, 'heat': a.heat_score} for a in arts]
    return result


def _load_news_rows(top_n: int = NEWS_INSIGHT_TOP_N) -> list[dict]:
    """今日新闻数据：今日要闻（is_digest）优先，无则近 7 天最新。"""
    items = list(NewsItem.objects.filter(is_digest=True)
                 .order_by('-ai_importance', '-heat_score')[:top_n])
    if not items:
        items = list(NewsItem.objects.order_by('-published_at')[:top_n])
    return [{'title': n.title, 'source': n.source_name} for n in items]


def _generate_trend_insight(hot_by_platform: dict[str, list[dict]],
                            news_rows: list[dict]) -> dict:
    """一次 DeepSeek 调用生成结构化趋势解读；失败/未配置 → 规则兜底（永不空白）。

    返回：{'hot': {'per_platform': {平台: 一句话}, 'overview': 跨平台整合},
           'news': 新闻整合, 'llm': bool}
    """
    empty = {
        'hot': {'points': [{'label': '提示', 'text': '暂无热点数据，请先运行「一键采集」。'}],
                'per_platform': {}},
        'news': '', 'llm': False,
    }
    if not any(hot_by_platform.values()) and not news_rows:
        return empty
    if not getattr(settings, 'DEEPSEEK_API_KEY', None):
        return _rule_fallback_insight(hot_by_platform, news_rows)
    try:
        text = invoke_sync(INSIGHT_SYSTEM, _build_insight_prompt(hot_by_platform, news_rows))
        parsed = _parse_insight_json(text)
        if parsed:
            return {**parsed, 'llm': True}
    except Exception as exc:  # noqa: BLE001
        logger.warning('trend insight LLM failed: %s', exc)
    return _rule_fallback_insight(hot_by_platform, news_rows)


def _build_insight_prompt(hot_by_platform: dict[str, list[dict]],
                          news_rows: list[dict]) -> str:
    """构造 prompt：热点按平台分组 + 新闻两段，要求 LLM 输出 JSON。"""
    hot_lines = [
        f'【{name}】\n' + '\n'.join(
            f'{i + 1}. {it["title"]}（热度 {it["heat"]}）'
            for i, it in enumerate(items)
        )
        for name, items in hot_by_platform.items() if items
    ]
    hot_block = '\n\n'.join(hot_lines) if hot_lines else '（无热点数据）'
    news_block = '\n'.join(
        f'{i + 1}. [{n["source"]}] {n["title"]}'
        for i, n in enumerate(news_rows[:NEWS_INSIGHT_TOP_N])
    ) or '（无新闻数据）'
    platform_names = '、'.join(name for name, items in hot_by_platform.items() if items) or '平台名'

    return (
        f'以下是今日全网热点（按平台分组，每平台取热度前 {PER_PLATFORM_TOP_N}）：\n\n{hot_block}\n\n'
        f'以下是今日新闻要闻：\n\n{news_block}\n\n'
        f'请输出 JSON（不要其它文字）：\n'
        f'{{"hot": {{"points": [{{"label": "共同焦点", "text": "..."}}, '
        f'{{"label": "平台差异", "text": "..."}}, {{"label": "值得关注", "text": "..."}}], '
        f'"per_platform": {{"{platform_names}": "该平台详细总结（2-3句，80-120字）", ...}}}}, '
        f'"news": "今日新闻整合一段话（100-150字）"}}\n'
        f'其中 points 是跨平台整合要点，用 3 个要点分点列出（label 自定，各自成段，不要挤成一段）。'
    )


def _parse_insight_json(raw: str | None) -> dict:
    """容错解析趋势解读 JSON（剥围栏/首尾大括号），返回 {'hot': {...}, 'news': ...}。"""
    if not raw:
        return {}
    text = raw.strip()
    fence = re.search(r'```(?:json)?\s*(.*?)\s*```', text, re.S)
    if fence:
        text = fence.group(1)
    start, end = text.find('{'), text.rfind('}')
    if start == -1 or end <= start:
        return {}
    try:
        data = json.loads(text[start:end + 1])
    except json.JSONDecodeError:
        return {}
    hot = data.get('hot') or {}
    per = hot.get('per_platform') or {}
    per_clean = {str(k): str(v)[:200] for k, v in per.items() if v}
    # points：优先列表 [{label,text}]，兼容 dict / 旧 overview 字符串
    points: list[dict] = []
    points_raw = hot.get('points')
    if isinstance(points_raw, list):
        for p in points_raw:
            if not isinstance(p, dict):
                continue
            label = str(p.get('label') or '').strip()[:20]
            text = str(p.get('text') or '').strip()[:300]
            if text:
                points.append({'label': label or '要点', 'text': text})
    elif isinstance(points_raw, dict):
        for k, v in points_raw.items():
            if v:
                points.append({'label': str(k), 'text': str(v)[:300]})
    if not points:
        legacy = str(hot.get('overview') or '').strip()
        if legacy:
            points.append({'label': '整合', 'text': legacy[:300]})
    news = str(data.get('news') or '').strip()[:300]
    if not points and not per_clean and not news:
        return {}
    return {'hot': {'points': points, 'per_platform': per_clean}, 'news': news}


def _rule_fallback_insight(hot_by_platform: dict[str, list[dict]],
                           news_rows: list[dict]) -> dict:
    """无 LLM 时的规则兜底：每平台 Top3 标题 + 跨平台要点 + 新闻标题。"""
    per_summary = {
        name: '；'.join(f'「{it["title"]}」（热度 {it["heat"]}）' for it in items[:3])
        for name, items in hot_by_platform.items() if items
    }
    points = _rule_points(hot_by_platform, news_rows)
    news_text = '；'.join(f'[{n["source"]}]{n["title"]}' for n in news_rows[:NEWS_INSIGHT_TOP_N])
    return {'hot': {'points': points, 'per_platform': per_summary},
            'news': news_text, 'llm': False}


def _rule_points(hot_by_platform: dict[str, list[dict]],
                 news_rows: list[dict]) -> list[dict]:
    """规则兜底的跨平台要点（分点）：共同焦点 / 平台差异 / 值得关注。"""
    flat = [it for items in hot_by_platform.values() for it in items]
    points: list[dict] = []
    if flat:
        top = max(flat, key=lambda x: x['heat'])
        points.append({'label': '共同焦点', 'text': f'「{top["title"]}」热度最高（{top["heat"]}）'})
    active = {name: items[0] for name, items in hot_by_platform.items() if items}
    if active:
        diffs = '；'.join(f'{name}主打「{it["title"]}」' for name, it in active.items())
        points.append({'label': '平台差异', 'text': diffs})
    if news_rows:
        n = news_rows[0]
        points.append({'label': '值得关注', 'text': f'{n["source"]}「{n["title"]}」'})
    if not points:
        points.append({'label': '提示', 'text': '暂无热点数据。'})
    return points


def insight_text(insight: dict) -> str:
    """把结构化趋势解读压平成展示文本（供 trends/feishu 等旧消费方），兼容旧 {text}/{overview} 形状。"""
    if not insight:
        return ''
    if 'text' in insight:  # 旧形状兼容
        return str(insight.get('text') or '')
    parts: list[str] = []
    hot = insight.get('hot') or {}
    points = hot.get('points') or []
    per_platform = hot.get('per_platform') or {}
    if points:
        parts.append('【热点】')
        for p in points:
            label = (p.get('label') or '').strip()
            text = (p.get('text') or '').strip()
            parts.append(f'{label}：{text}' if label else text)
    elif hot.get('overview'):  # 兼容旧 overview 字符串
        parts.append('【热点】')
        parts.append(str(hot['overview']).strip())
    for name, txt in per_platform.items():
        if txt:
            parts.append(f'{name}：{txt}')
    news = (insight.get('news') or '').strip()
    if news:
        parts.append('【新闻】' + news)
    return '\n'.join(parts)


# ---- ② 关键词云 ----

def _build_keyword_cloud(rows: list[dict], topk: int = KEYWORD_CLOUD_TOPK) -> list[dict]:
    """jieba 加权词频 → [{name, value}]，排除停用词/过短词/纯数字。"""
    all_text = ' '.join(f'{r["title"]} {r.get("summary", "")}'.strip() for r in rows)
    if not all_text.strip():
        return []
    pairs = jieba.analyse.extract_tags(all_text, topK=topk * 2, withWeight=True)
    return [
        {'name': w, 'value': round(wt, 2)}
        for w, wt in pairs
        if w not in STOP_WORDS and len(w) >= 2 and not re.fullmatch(r'\d+(?:\.\d+)?', w)
    ][:topk]


# ---- 文章级回写（保住 /api/articles/ chip、export_report、trend_overview 回退）----

def _write_article_fields(rows: list[dict], generated_at) -> None:
    for r in rows:
        if not r.get('id'):
            continue
        HotArticle.objects.filter(pk=r['id']).update(
            ai_keywords=r['keywords'][:8],
            ai_sentiment=r['sentiment'],
            ai_analyzed_at=generated_at,
        )
