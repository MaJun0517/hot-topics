"""飞书机器人推送服务 — 速报/要闻渲染（Markdown + Card 2.0 交互卡片）+ 直连 OpenAPI 发送 + 历史落库。

直连飞书 OpenAPI（`FEISHU_APP_ID` + `FEISHU_APP_SECRET` 换 tenant_access_token，bot 身份发送），
不依赖 lark-cli。接收人 `FEISHU_USER_ID` / `FEISHU_CHAT_ID` 从 settings/.env 读取，也支持显式指定。
推送默认发交互卡片（Card 2.0），可回退 Markdown；每次推送落一条 PushRecord 供历史查询。

对外入口：
- `push_report()` / `push_news_digest()`：返回状态字符串（向后兼容，默认卡片）
- `do_push()`：结构化入口（REST API 与 AI 工具共用），返回 {ok, message, message_id, ...}
"""
from __future__ import annotations

import json
import time
from datetime import datetime, timedelta

import httpx
from django.conf import settings
from django.utils import timezone

from myapp.models import HotArticle, Platform, PushRecord, TrendAnalysis
from myapp.services.analysis import insight_text

PUSH_SUCCESS_PREFIX = '飞书推送成功'


# ---------- 报告内容构建（Markdown）----------

def _hot_insight_lines(limit: int = 2000) -> list[str]:
    """热点 AI 分析：仅 trend_insight 的【热点】部分（points + per_platform），不混入【新闻】。

    无快照回退文章级 ai_summary。
    """
    snapshot = TrendAnalysis.objects.first()
    if snapshot is not None:
        ti = snapshot.payload.get('trend_insight') or {}
        if ti.get('hot'):
            text = insight_text({'hot': ti['hot']})
            if text:
                return ['🤖 **AI 分析**', f'> {text[:limit]}']
    notes: list[str] = []
    for s in HotArticle.objects.exclude(ai_summary='').order_by('-heat_score'):
        t = s.ai_summary.strip()
        if t and t not in notes:
            notes.append(t)
    if not notes:
        return []
    return ['🤖 **AI 分析**'] + [f'> {n[:limit]}' for n in notes[:3]]


def _news_insight_lines(limit: int = 2000) -> list[str]:
    """新闻 AI 分析：仅 trend_insight.news 字符串（【新闻】段），与热点分析区分开。"""
    snapshot = TrendAnalysis.objects.first()
    if snapshot is not None:
        news = (snapshot.payload.get('trend_insight') or {}).get('news') or ''
        news = news.strip()
        if news:
            return ['🤖 **AI 分析**', f'> {news[:limit]}']
    return []


def build_report() -> str:
    """生成飞书热点速报 Markdown：AI 分析 + 跨平台热度最高 10 条（注明平台）。"""
    today_str = datetime.now().strftime('%Y年%m月%d日')
    lines = [f'📊 每日热点速报 ({today_str})', '']

    ai_lines = _hot_insight_lines()
    if ai_lines:
        lines += ai_lines
        lines.append('')

    top10 = list(HotArticle.objects.order_by('-heat_score')[:10])
    if top10:
        lines.append('**🔥 全平台热度 Top10**')
        lines += [_article_line(i, a, with_platform=True) for i, a in enumerate(top10, 1)]
        lines.append('')

    lines.append('---')
    lines.append('⚡ 多平台热点聚合 | 自动抓取 + AI 分析')
    return '\n'.join(lines)


def _format_heat(heat_score: int) -> str:
    """热度格式化：≥10000 转'万'"""
    if heat_score >= 10000:
        val = heat_score / 10000
        if heat_score % 10000 == 0:
            return f'{int(val)}万'
        return f'{val:.1f}万'.replace('.0万', '万')
    return str(heat_score) if heat_score > 0 else ''


def _heat_label(article: HotArticle) -> str:
    """根据结构化 hot_level 选择 emoji 标签（不再靠匹配 summary 文本）"""
    if article.hot_level == 5:
        return '💥爆'
    if article.heat_score > 0:
        return '🔥'
    return '📡'


def _news_line(idx: int, n) -> str:
    """一条新闻条目的 markdown 行（链接 + 同题/借热 + AI 摘要）。

    编号用 `**N.**` 加粗——飞书卡片 markdown 会把 `1. ` 当有序列表语法吞掉编号。
    """
    heat_part = f'  借热 {_format_heat(n.heat_score)}' if n.heat_score else ''
    cluster_part = f'  ({n.cluster_size}篇同题)' if n.cluster_size > 1 else ''
    line = f'**{idx}.** [{n.title}]({n.source_url}){cluster_part}{heat_part}'
    if n.ai_summary:
        line += f'\n   > {n.ai_summary[:120]}'
    return line


def _group_news_by_source(per_source: int = 3, hours: int = 72) -> list[tuple[str, list]]:
    """按新闻来源分组，每来源取近 hours 小时内前 per_source 条（ai_importance + heat 排序）。

    不限定 is_digest——digest 只标记部分来源，否则凤凰/财新整源缺失。
    """
    from myapp.models import NewsItem
    cutoff = timezone.now() - timedelta(hours=hours)
    qs = NewsItem.objects.filter(published_at__gte=cutoff).order_by('-ai_importance', '-heat_score')
    grouped: dict[str, list] = {}
    for n in qs:
        grouped.setdefault(n.source_name, []).append(n)
    return [(src, items[:per_source]) for src, items in grouped.items() if items]


def build_news_digest_report() -> str:
    """生成飞书每日要闻 Markdown：AI 分析 + 每个新闻来源前 3 条。"""
    today_str = datetime.now().strftime('%Y年%m月%d日')
    lines = [f'📰 每日要闻 ({today_str})', '']

    ai_lines = _news_insight_lines()
    if ai_lines:
        lines += ai_lines
        lines.append('')

    grouped = _group_news_by_source(3)
    if not grouped:
        lines.append('今日暂无要闻。')
    else:
        counter = 0
        for source, items in grouped:
            lines.append(f'**🏛 {source}**')
            for n in items:
                counter += 1
                lines.append(_news_line(counter, n))
            lines.append('')

    lines.append('---')
    lines.append('⚡ 官方权威新闻聚合 | 自动采集 + AI 精筛')
    return '\n'.join(lines)


# ---------- 卡片构建（Card 2.0）----------

def _article_line(idx: int, article: HotArticle, with_platform: bool = False) -> str:
    """一条热榜条目的 markdown 行（带链接与热度标签；with_platform 时注明平台）。

    编号用 `**N.**` 加粗——飞书卡片 markdown 会把 `1. ` 当有序列表语法吞掉编号。
    """
    heat = _format_heat(article.heat_score)
    label = _heat_label(article)
    heat_part = f'  {label} {heat}'.rstrip() if heat else f'  {label}'
    plat = f' [{article.platform.name}]' if with_platform and article.platform else ''
    return f'**{idx}.** [{article.title}]({article.source_url}){plat}{heat_part}'


def _md_card(text: str) -> dict:
    return {'tag': 'markdown', 'content': text}


def _column(md_text: str) -> dict:
    """Card 2.0 分栏内的一列（width=weighted 需配 weight）。"""
    return {'tag': 'column', 'width': 'weighted', 'weight': 1, 'elements': [_md_card(md_text)]}


def _column_set(*columns: dict) -> dict:
    """Card 2.0 横向分栏容器——子节点必须是 `column`（用 `columns` 数组）。"""
    return {'tag': 'column_set', 'columns': list(columns)}


def build_report_card() -> dict:
    """热点速报 Card 2.0：AI 分析 + 跨平台热度最高 10 条（注明平台）+ 页脚。

    遵循 lark-im 卡片规范：分组用 column_set 容器而非一路 hr 平铺，body 单一焦点。
    """
    today_str = datetime.now().strftime('%Y年%m月%d日')
    elements: list[dict] = []

    # AI 分析（跨平台 AI 洞察）
    ai_lines = _hot_insight_lines()
    if ai_lines:
        elements.append(_md_card('\n'.join(ai_lines)))

    # 跨平台热度最高 10 条，注明平台（单列，连续编号 1-10）
    top10 = list(HotArticle.objects.order_by('-heat_score')[:10])
    if top10:
        lines = ['**🔥 全平台热度 Top10**']
        lines += [_article_line(i, a, with_platform=True) for i, a in enumerate(top10, 1)]
        elements.append(_md_card('\n'.join(lines)))

    elements.append(_md_card('⚡ 多平台热点聚合 | 自动抓取 + AI 分析'))

    return {
        'schema': '2.0',
        'header': {
            'title': {'tag': 'plain_text', 'content': '📊 每日热点速报'},
            'subtitle': {'tag': 'plain_text', 'content': today_str},
            'template': 'blue',
        },
        'body': {'direction': 'vertical', 'elements': elements},
    }


def build_news_digest_card() -> dict:
    """每日要闻 Card 2.0：AI 分析 + 每个新闻来源前 3 条 + 页脚。"""
    today_str = datetime.now().strftime('%Y年%m月%d日')
    elements: list[dict] = []

    # AI 分析（复用跨平台 AI 洞察）
    ai_lines = _news_insight_lines()
    if ai_lines:
        elements.append(_md_card('\n'.join(ai_lines)))

    # 每个新闻来源前 3 条：单列堆叠，跨来源连续编号 1.2.3.
    grouped = _group_news_by_source(3)
    if not grouped:
        elements.append(_md_card('今日暂无要闻。'))
    else:
        counter = 0
        for source, items in grouped:
            lines = [f'**🏛 {source}**']
            for n in items:
                counter += 1
                lines.append(_news_line(counter, n))
            elements.append(_md_card('\n'.join(lines)))

    elements.append(_md_card('⚡ 官方权威新闻聚合 | 自动采集 + AI 精筛'))

    return {
        'schema': '2.0',
        'header': {
            'title': {'tag': 'plain_text', 'content': '📰 每日要闻'},
            'subtitle': {'tag': 'plain_text', 'content': today_str},
            'template': 'green',
        },
        'body': {'direction': 'vertical', 'elements': elements},
    }


# ---------- 接收人解析 ----------

def _resolve_recipient(recipient: str | None, recipient_type: str) -> tuple[str, str]:
    """解析接收人：显式 recipient 优先；否则按类型回退默认配置（user→FEISHU_USER_ID / chat→FEISHU_CHAT_ID）。"""
    rtype = 'chat' if recipient_type == 'chat' else 'user'
    if recipient:
        return recipient.strip(), rtype
    if rtype == 'chat':
        return settings.FEISHU_CHAT_ID, rtype
    return settings.FEISHU_USER_ID, rtype


# ---------- 发送层（直连飞书 OpenAPI，bot 身份）----------

_TOKEN_CACHE: dict = {'token': '', 'expires_at': 0}
_HTTP_TIMEOUT = 15


def _get_tenant_token() -> str:
    """获取并缓存 tenant_access_token（app_id+app_secret 换取，约 2h 过期）。"""
    now = time.time()
    if _TOKEN_CACHE['token'] and _TOKEN_CACHE['expires_at'] > now + 60:
        return _TOKEN_CACHE['token']
    resp = httpx.post(
        'https://open.feishu.cn/open-apis/auth/v3/tenant_access_token/internal',
        json={'app_id': settings.FEISHU_APP_ID, 'app_secret': settings.FEISHU_APP_SECRET},
        timeout=_HTTP_TIMEOUT,
    )
    resp.raise_for_status()
    data = resp.json()
    if data.get('code') != 0:
        raise RuntimeError(f'获取飞书 tenant_access_token 失败: {data.get("msg")}')
    _TOKEN_CACHE['token'] = data['tenant_access_token']
    _TOKEN_CACHE['expires_at'] = now + int(data.get('expire', 7200))
    return _TOKEN_CACHE['token']


def _post_message(receive_id: str, receive_id_type: str, msg_type: str,
                  content: dict) -> tuple[bool, str, str | None]:
    """直连飞书 im/v1/messages 发送，返回 (ok, message, message_id)。"""
    try:
        token = _get_tenant_token()
    except Exception as e:
        return False, f'飞书推送失败: {e}', None
    try:
        resp = httpx.post(
            'https://open.feishu.cn/open-apis/im/v1/messages',
            params={'receive_id_type': receive_id_type},
            headers={'Authorization': f'Bearer {token}'},
            json={'receive_id': receive_id, 'msg_type': msg_type,
                  'content': json.dumps(content, ensure_ascii=False)},
            timeout=_HTTP_TIMEOUT,
        )
        resp.raise_for_status()
        data = resp.json()
        if data.get('code') == 0:
            return True, PUSH_SUCCESS_PREFIX, data.get('data', {}).get('message_id')
        return False, f'飞书推送失败: {data.get("msg")}', None
    except httpx.HTTPError as e:
        return False, f'飞书推送失败: {e}', None


def _save_payload(payload: str, filename: str) -> None:
    """保存发送内容到 logs/（方便排查），不污染项目根。"""
    logs_dir = settings.BASE_DIR / 'logs'
    logs_dir.mkdir(exist_ok=True)
    (logs_dir / filename).write_text(payload, encoding='utf-8')


def _send_card(card: dict, filename: str = 'feishu_card.json',
               recipient: str | None = None, recipient_type: str = 'user'
               ) -> tuple[bool, str, str | None]:
    """发送 Card 2.0 交互卡片，返回 (ok, message, message_id)。"""
    if not recipient:
        if recipient_type == 'chat':
            return False, '未配置 FEISHU_CHAT_ID，跳过飞书推送', None
        return False, '未配置 FEISHU_USER_ID，跳过飞书推送', None
    rtype = 'chat_id' if recipient_type == 'chat' else 'open_id'
    _save_payload(json.dumps(card, ensure_ascii=False, separators=(',', ':')), filename)
    return _post_message(recipient, rtype, 'interactive', card)


def _send_markdown(text: str, filename: str = 'feishu_report.md',
                   recipient: str | None = None, recipient_type: str = 'user'
                   ) -> tuple[bool, str, str | None]:
    """发送 Markdown 文本（转 post 格式），返回 (ok, message, message_id)。"""
    if not recipient:
        if recipient_type == 'chat':
            return False, '未配置 FEISHU_CHAT_ID，跳过飞书推送', None
        return False, '未配置 FEISHU_USER_ID，跳过飞书推送', None
    rtype = 'chat_id' if recipient_type == 'chat' else 'open_id'
    post_content = {'zh_cn': {'content': [[{'tag': 'md', 'text': text}]]}}
    _save_payload(text, filename)
    return _post_message(recipient, rtype, 'post', post_content)


# ---------- 结构化入口（REST API 与 AI 工具共用）----------

def do_push(report_type: str = 'report', recipient: str | None = None,
            recipient_type: str = 'user', channel: str = 'card') -> dict:
    """构建 → 发送 → 落 PushRecord → 返回结构化结果（失败也落库）。"""
    report_type = 'digest' if report_type in ('digest', 'news', '要闻') else 'report'
    channel = 'markdown' if channel != 'card' else 'card'
    recipient, rtype = _resolve_recipient(recipient, recipient_type)

    if channel == 'card':
        content = build_news_digest_card() if report_type == 'digest' else build_report_card()
        filename = 'feishu_digest_card.json' if report_type == 'digest' else 'feishu_report_card.json'
        ok, msg, mid = _send_card(content, filename, recipient, rtype)
    else:
        content = build_news_digest_report() if report_type == 'digest' else build_report()
        filename = 'feishu_news_digest.md' if report_type == 'digest' else 'feishu_report.md'
        ok, msg, mid = _send_markdown(content, filename, recipient, rtype)

    preview = json.dumps(content, ensure_ascii=False, separators=(',', ':')) if isinstance(content, dict) else content
    rec = PushRecord.objects.create(
        report_type=report_type, channel=channel, recipient_type=rtype,
        recipient=recipient or '', status='success' if ok else 'failed',
        error_message='' if ok else msg, message_id=mid or '',
        content_preview=preview[:500],
    )
    return {
        'ok': ok, 'message': msg, 'message_id': mid,
        'recipient': recipient, 'recipient_type': rtype,
        'record_id': rec.id, 'report_type': report_type, 'channel': channel,
    }


# ---------- 公有字符串入口（向后兼容）----------

def push_report(recipient: str | None = None, recipient_type: str = 'user',
                as_card: bool = True) -> str:
    """构建并推送飞书热点速报，返回状态字符串。默认发交互卡片。"""
    return do_push('report', recipient, recipient_type, 'card' if as_card else 'markdown')['message']


def push_news_digest(recipient: str | None = None, recipient_type: str = 'user',
                     as_card: bool = True) -> str:
    """构建并推送飞书每日要闻，返回状态字符串。默认发交互卡片。"""
    return do_push('digest', recipient, recipient_type, 'card' if as_card else 'markdown')['message']


def send_text(recipient: str, text: str, recipient_type: str = 'user') -> tuple[bool, str, str | None]:
    """发任意 markdown 文本给指定用户/群（飞书对话回发用）。

    不走 do_push、不落 PushRecord——对话回复不是速报/要闻推送。
    """
    return _send_markdown(text, filename='feishu_chat_reply.md',
                          recipient=recipient, recipient_type=recipient_type)
