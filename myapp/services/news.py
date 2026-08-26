"""新闻模块 — 资讯流采集漏斗。

无"热"概念的内容（RSS/资讯）走独立 `NewsItem` 表，不进热榜查询：
  采集 → 硬过滤 → 去重 → 借热度打分 → 聚类 → AI 精筛 → 每日要闻。

成本递进：前四层纯规则/jieba 免费，LLM 只在聚类后的候选集上跑一次（cap 40）。
内部条目为 dict：{title, url, content, heat_score, published_at, source_name}。
"""
from __future__ import annotations

import hashlib
import json
import logging
import math
import re
from datetime import timedelta
from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit, urlparse

from django.conf import settings
from django.utils import timezone

from myapp.models import HotArticle, NewsItem, Source
from myapp.services.ai import call_llm_sync, extract_keywords, llm_enabled
from myapp.services.collectors import run_source

logger = logging.getLogger(__name__)

# ---- 漏斗参数 ----
# 新鲜度窗口与保留窗口(NEWS_RETENTION_DAYS=7)对齐：RSS 源（如少数派 Matrix）是精选内容，
# 常滞后 2-5 天，窗口太紧会把合法内容全滤掉。筛龄由 AI 精筛 + 排序 + 保留裁剪负责。
NEWS_FRESHNESS_HOURS = 168           # 只看近 7 天内的内容
NEWS_DIGEST_TOP_N = 12               # 每日要闻总条数（官方+科技两个区块各半）
NEWS_DIGEST_PER_CATEGORY = 6         # 每个分类区块独立取前 N 入选要闻
NEWS_AI_CANDIDATE_CAP = 40           # AI 精筛候选上限（成本护栏）
NEWS_CLUSTER_JACCARD = 0.5           # 同事件聚类的关键词 Jaccard 阈值
NEWS_BORROW_HEAT_WINDOW_HOURS = 24   # 借热度：匹配近 N 小时热榜标题
NEWS_MIN_TITLE_LEN = 6               # 标题最短长度
NEWS_MAX_BORROW_HEAT = 1_000_000     # 借热度上限（防单条爆炸）
# 聚合站/导航页黑名单（垃圾源）
NEWS_BLOCKED_HOSTS = {'rebang.today', 'tophub.today'}

# AI 企业源：只保留"产品/发布级"信息，过滤 API 文档/功能说明类噪音
# （如 DeepSeek 的 "FIM 补全（Beta）"/"Files API"，用户视角属于没用的 API 指南）
AI_COMPANY_SOURCES = {'OpenAI', 'DeepSeek', 'Anthropic', 'Google DeepMind'}
AI_DOC_NOISE_KEYWORDS = (
    'api', 'beta', 'sdk', '指南', '文档', '教程', '参考', '快速开始', '示例',
    '接入', 'changelog', '更新日志', 'tutorial', 'documentation', 'reference',
    'getting started', 'getting-started',
)


# ---------- 1. 采集 ----------

def collect_news_items() -> list[dict]:
    """采集所有 news 分类源的原始条目（跨源汇总，不走 save_items 的 per-platform 删除）。"""
    collected: list[dict] = []
    for source in Source.objects.filter(is_active=True, platform__category='news'):
        got, err = run_source(source)
        source.last_collected_at = timezone.now()
        source.last_result = {
            'status': 'ok' if got else ('error' if err else 'empty'),
            'count': len(got), 'message': err,
        }
        source.save(update_fields=['last_collected_at', 'last_result'])
        for it in got:
            collected.append({
                'title': (it.title or '').strip(),
                'url': it.url,
                'content': it.content or '',
                'heat_score': it.heat_score or 0,
                'published_at': it.published_at,
                'source_name': source.name,
                'category': source.news_category or 'tech',
            })
    return collected


# ---------- 2. 硬过滤（免费） ----------

def hard_filter(items: list[dict]) -> list[dict]:
    """规则硬过滤：无 url / 标题过短 / 超新鲜度窗口 / 纯停用词 / 黑名单域名。"""
    cutoff = timezone.now() - timedelta(hours=NEWS_FRESHNESS_HOURS)
    out: list[dict] = []
    for it in items:
        if not it.get('url'):
            continue
        title = it.get('title') or ''
        if len(title) < NEWS_MIN_TITLE_LEN:
            continue
        pa = it.get('published_at')
        if pa and pa < cutoff:
            continue
        if not extract_keywords(title):
            continue
        try:
            host = urlparse(it['url']).netloc.lower()
        except Exception:  # noqa: BLE001
            host = ''
        if host in NEWS_BLOCKED_HOSTS:
            continue
        # AI 企业源：过滤 API 文档/功能说明类噪音（产品为主）。
        # 标题关键词 + URL 文档路径双保险（如 DeepSeek 的 feed 全是 api-docs.deepseek.com/guides/ 页）
        if it.get('source_name') in AI_COMPANY_SOURCES:
            low_title = title.lower()
            low_url = (it.get('url') or '').lower()
            if any(kw in low_title for kw in AI_DOC_NOISE_KEYWORDS):
                continue
            if any(marker in low_url for marker in ('/guides/', '/docs/', 'api-docs.')):
                continue
        out.append(it)
    return out


# ---------- 3. 去重（免费） ----------

def _normalize_url(url: str) -> str:
    try:
        parts = urlsplit(url)
        qs = [(k, v) for k, v in parse_qsl(parts.query) if not k.startswith('utm_')]
        path = parts.path.rstrip('/') or '/'
        return urlunsplit((parts.scheme, parts.netloc.lower(), path, urlencode(qs), ''))
    except Exception:  # noqa: BLE001
        return url


def _normalize_title(title: str) -> str:
    return re.sub(r'\s+', '', title or '').lower()


def dedup(items: list[dict]) -> list[dict]:
    """URL 归一化 + 标题归一化去重，保留首发。"""
    seen_url: set[str] = set()
    seen_title: set[str] = set()
    out: list[dict] = []
    for it in items:
        key = _normalize_url(it['url'])
        if key in seen_url:
            continue
        seen_url.add(key)
        t = _normalize_title(it['title'])
        if t and t in seen_title:
            continue
        seen_title.add(t)
        it['dedup_key'] = key
        out.append(it)
    return out


# ---------- 4. 借热度打分（免费） ----------

def _load_hot_rows() -> list[tuple[str, int]]:
    """预加载近窗口内热榜标题+热度（整个漏斗只查一次，内存匹配）。"""
    cutoff = timezone.now() - timedelta(hours=NEWS_BORROW_HEAT_WINDOW_HOURS)
    return list(
        HotArticle.objects.filter(platform__category='hot', updated_at__gte=cutoff)
        .values_list('title', 'heat_score')
    )


def borrow_heat(item: dict, hot_rows: list[tuple[str, int]]) -> int:
    """新闻标题关键词命中热榜标题 → 累加热度（借热度 = 热点代理信号）。"""
    kws = [k for k in extract_keywords(item.get('title') or '', topk=5)]
    if not kws:
        return 0
    total = 0
    for kw in kws:
        for title, heat in hot_rows:
            if kw and kw in title:
                total += heat
    return min(total, NEWS_MAX_BORROW_HEAT)


def apply_borrow_heat(items: list[dict], hot_rows: list[tuple[str, int]]) -> list[dict]:
    for it in items:
        it['heat_score'] = (it.get('heat_score') or 0) + borrow_heat(it, hot_rows)
    return items


# ---------- 5. 聚类（免费，O(n²) 贪心） ----------

def _cluster_keywords(item: dict) -> set[str]:
    """聚类用关键词：topk=3 聚焦实体词（描述性词会让 Jaccard 稀释，导致同题不合并）。"""
    return set(extract_keywords(item.get('title') or '', topk=3))


def cluster(items: list[dict]) -> list[dict]:
    """同事件聚类：关键词集 Jaccard≥阈值 归并；rep=簇内借热最高者。"""
    clusters: list[dict] = []
    for it in items:
        kws = _cluster_keywords(it)
        joined = None
        for c in clusters:
            j = len(kws & c['kws']) / max(1, len(kws | c['kws']))
            if j >= NEWS_CLUSTER_JACCARD:
                joined = c
                break
        if joined is None:
            joined = {'kws': kws, 'items': [], 'rep': None}
            clusters.append(joined)
        joined['items'].append(it)
        if joined['rep'] is None or (it.get('heat_score') or 0) > (joined['rep'].get('heat_score') or 0):
            joined['rep'] = it
    for c in clusters:
        c['cluster_key'] = hashlib.sha1(''.join(sorted(c['kws'])).encode()).hexdigest()[:16]
        c['cluster_size'] = len(c['items'])
    return clusters


# ---------- 6. AI 精筛（成本护栏：一次调用，cap 40） ----------

def _heuristic_importance(cluster: dict) -> int:
    """无 LLM 时的启发式重要度：借热度对数分位 + 同题篇数加成。1..10。"""
    heat = cluster['rep'].get('heat_score') or 0
    base = 0
    if heat > 0:
        base += min(6, int(math.log10(heat + 1)))  # 借热度数量级 → 1..6
    base += min(3, cluster['cluster_size'])        # 报道数 → 1..3
    return min(10, base + 1)


def _build_select_prompt(cand: list[dict]) -> str:
    lines = [
        f"[{i}] 标题：{c['rep']['title'][:80]} | 来源：{c['rep'].get('source_name', '')} | "
        f"借热：{c['rep'].get('heat_score', 0)} | 同题：{c['cluster_size']}篇"
        for i, c in enumerate(cand)
    ]
    return (
        "你是中文资讯主编。以下是今日候选新闻（同事件已聚类为一行），请对每条给出"
        " importance（1-10，越高越重要，综合新闻价值/影响力/新颖性）。\n"
        "判断原则：**产品为主**——新产品/模型发布、开源、重大能力上线、定价调整、"
        "重要公司动态（融资/合作/人事）优先；API 文档、开发指南、教程、版本号小改动视为噪音给低分。\n\n"
        + "\n".join(lines) +
        '\n\n只输出 JSON（不要其它文字，每条都要有）：{"items":[{"idx":<数字>,'
        '"importance":<1-10整数>,"summary":"<一句中文摘要>","reason":"<一句评分理由>"}]}。'
        f'importance 排前 {NEWS_DIGEST_PER_CATEGORY} 的官方新闻 + 排前 '
        f'{NEWS_DIGEST_PER_CATEGORY} 的科技新闻将入选每日要闻。'
    )


def _parse_select_json(raw: str | None) -> dict[int, dict]:
    """容错解析 LLM 输出（剥代码围栏/首尾大括号，逐条兜底），返回 {idx: {...}}。"""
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
    result: dict[int, dict] = {}
    for it in data.get('items') or []:
        try:
            idx = int(it.get('idx'))
            result[idx] = {
                'importance': max(1, min(10, int(it.get('importance', 5)))),
                'summary': str(it.get('summary', ''))[:300],
                'reason': str(it.get('reason', ''))[:300],
            }
        except (TypeError, ValueError, AttributeError):
            continue
    return result


def ai_select(clusters: list[dict]) -> list[dict]:
    """对候选簇做 AI 打分（成本护栏 cap 40），返回**所有簇**的代表篇入库，
    只候选簇可入选要闻（每分类前 N）。LLM 关闭时启发式兜底。"""
    # 候选：每分类（官方/科技）独立取前 cap//2，避免官方高热度挤掉科技候选
    cand_idx: list[int] = []
    for cat in ('official', 'tech'):
        cat_clusters = [i for i in range(len(clusters))
                        if (clusters[i]['rep'].get('category') or 'tech') == cat]
        cat_clusters.sort(
            key=lambda i: (clusters[i]['rep'].get('heat_score', 0), clusters[i]['cluster_size']),
            reverse=True,
        )
        cand_idx.extend(cat_clusters[:NEWS_AI_CANDIDATE_CAP // 2])
    cand = [clusters[i] for i in cand_idx]

    # 候选打分（LLM 按 prompt 中的位置 idx 评分）
    scored: dict[int, dict] = {}
    if llm_enabled():
        raw = call_llm_sync(_build_select_prompt(cand), max_tokens=2000,
                            temperature=0.3)
        scored = _parse_select_json(raw)
        if scored:
            logger.info('news ai_select: LLM 打分 %d/%d 条', len(scored), len(cand))

    def _importance(pos, cluster) -> int:
        if pos in scored:
            return scored[pos]['importance']
        return _heuristic_importance(cluster)

    # 每个分类（官方/科技）独立取候选内前 N 入选要闻
    digest_positions: set[int] = set()
    for cat in ('official', 'tech'):
        cat_pos = sorted(
            (p for p in range(len(cand))
             if (cand[p]['rep'].get('category') or 'tech') == cat),
            key=lambda p: _importance(p, cand[p]), reverse=True,
        )
        digest_positions.update(cat_pos[:NEWS_DIGEST_PER_CATEGORY])
    digest_urls = {cand[p]['rep']['url'] for p in digest_positions}

    # 保存所有簇的代表篇（资讯流全量）；只候选簇可入选要闻
    selected: list[dict] = []
    for ci, c in enumerate(clusters):
        rep = c['rep']
        is_cand = ci in cand_idx
        pos = cand_idx.index(ci) if is_cand else None
        selected.append({
            'title': rep['title'][:300],
            'url': rep['url'],
            'content': rep.get('content', ''),
            'source_name': rep.get('source_name', ''),
            'category': rep.get('category') or 'tech',
            'heat_score': rep.get('heat_score', 0),
            'importance': _importance(pos, c) if is_cand else _heuristic_importance(c),
            'summary': scored[pos]['summary'] if (is_cand and pos in scored) else '',
            'reason': scored[pos]['reason'] if (is_cand and pos in scored) else '',
            'cluster_key': c['cluster_key'],
            'cluster_size': c['cluster_size'],
            'published_at': rep.get('published_at'),
            'is_digest': rep['url'] in digest_urls,
        })
    return selected


# ---------- 7. 入库 ----------

def save_news_items(selected: list[dict]) -> tuple[int, int]:
    """按 source_url upsert；重刷 digest 标记；按保留窗口剪旧。"""
    now = timezone.now()
    created = updated = 0
    digest_urls: set[str] = set()
    for p in selected:
        obj, was = NewsItem.objects.update_or_create(
            source_url=p['url'],
            defaults={
                'title': p['title'][:300],
                'content': p.get('content', '') or '',
                'source_name': p.get('source_name', ''),
                'category': p.get('category') or 'tech',
                'heat_score': p.get('heat_score', 0),
                'ai_importance': p.get('importance', 0),
                'ai_summary': p.get('summary', '') or '',
                'ai_reason': p.get('reason', '') or '',
                'cluster_key': p.get('cluster_key', ''),
                'cluster_size': p.get('cluster_size', 1),
                'is_digest': p.get('is_digest', False),
                'published_at': p.get('published_at') or now,
            },
        )
        if was:
            obj.first_seen_at = now
            obj.save(update_fields=['first_seen_at'])
            created += 1
        else:
            updated += 1
        if p.get('is_digest'):
            digest_urls.add(p['url'])

    # 清掉不再入选今日要闻的旧标记
    NewsItem.objects.filter(is_digest=True).exclude(source_url__in=digest_urls) \
        .update(is_digest=False)
    # 剪旧：超保留窗口且非 digest
    cutoff = now - timedelta(days=settings.NEWS_RETENTION_DAYS)
    NewsItem.objects.filter(published_at__lt=cutoff, is_digest=False).delete()
    return created, updated


# ---------- 编排 ----------

def run_news_funnel() -> dict:
    """完整漏斗：采集 → 硬过滤 → 去重 → 借热度 → 聚类 → AI 精筛 → 入库。"""
    raw = collect_news_items()
    stats: dict = {'collected': len(raw)}

    filtered = hard_filter(raw)
    stats['after_filter'] = len(filtered)

    deduped = dedup(filtered)
    stats['after_dedup'] = len(deduped)

    hot_rows = _load_hot_rows()
    heated = apply_borrow_heat(deduped, hot_rows)

    clusters = cluster(heated)
    stats['clusters'] = len(clusters)

    selected = ai_select(clusters)
    created, updated = save_news_items(selected)
    stats['created'] = created
    stats['updated'] = updated
    stats['digest'] = sum(1 for s in selected if s.get('is_digest'))
    return stats


def run_news_digest() -> dict:
    """不重采：用现有 NewsItem（近新鲜度窗口）重建聚类 + 精筛 + 重标 digest。"""
    cutoff = timezone.now() - timedelta(hours=NEWS_FRESHNESS_HOURS)
    qs = NewsItem.objects.filter(published_at__gte=cutoff)
    items = [{
        'title': n.title, 'url': n.source_url, 'content': n.content,
        'heat_score': n.heat_score, 'published_at': n.published_at,
        'source_name': n.source_name, 'category': n.category or 'tech',
    } for n in qs]
    clusters = cluster(items)
    selected = ai_select(clusters)
    created, updated = save_news_items(selected)
    return {
        'count': len(items), 'clusters': len(clusters),
        'created': created, 'updated': updated,
        'digest': sum(1 for s in selected if s.get('is_digest')),
    }
