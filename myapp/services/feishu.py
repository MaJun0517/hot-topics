"""飞书机器人推送服务 — 速报渲染 + lark-cli 路径探测 + 发送。

接收人 `FEISHU_USER_ID` 从 settings/.env 读取，不再硬编码在源码。
"""
from __future__ import annotations

import os
import shutil
import subprocess
from datetime import datetime

from django.conf import settings

from myapp.models import HotArticle, Platform, TrendAnalysis
from myapp.services.analysis import insight_text


def build_report() -> str:
    """生成飞书热点速报 Markdown"""
    today_str = datetime.now().strftime('%Y年%m月%d日')
    lines = [f'📊 每日热点速报 ({today_str})', '']

    # AI 趋势洞察：优先最新分析快照（trend_insight），回退旧文章级 ai_summary
    ai_notes: list[str] = []
    snapshot = TrendAnalysis.objects.first()
    if snapshot is not None:
        text = insight_text(snapshot.payload.get('trend_insight') or {})
        if text:
            ai_notes.append(text)
    if not ai_notes:
        summaries = HotArticle.objects.exclude(ai_summary='').order_by('-heat_score')
        for s in summaries:
            text = s.ai_summary.strip()
            if text and text not in ai_notes:
                ai_notes.append(text)

    for p in Platform.objects.filter(is_active=True):
        top5 = HotArticle.objects.filter(platform=p).order_by('-heat_score')[:5]
        if not top5:
            continue
        lines.append(f'**{p.icon} {p.name}**')
        for i, a in enumerate(top5, 1):
            heat = _format_heat(a.heat_score)
            label = _heat_label(a)
            heat_part = f'  {label} {heat}'.rstrip() if heat else f'  {label}'
            lines.append(f'{i}. [{a.title}]({a.source_url}){heat_part}')
        lines.append('')

    # 附加 AI 趋势摘要
    if ai_notes:
        lines.append('---')
        lines.append('🤖 **AI 趋势洞察**')
        for note in ai_notes[:3]:
            lines.append(f'> {note[:300]}')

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


def _resolve_lark() -> tuple[str | None, str | None]:
    """解析 node.exe 与 lark-cli 入口脚本 run.js 的完整路径"""
    node_exe = shutil.which('node') or shutil.which('node.exe')
    lark_run_js = None
    for npm_base in [
        os.path.expandvars(r'%APPDATA%\npm'),
        os.path.expandvars(r'%LOCALAPPDATA%\npm'),
    ]:
        candidate = os.path.join(npm_base, 'node_modules', '@larksuite', 'cli', 'scripts', 'run.js')
        if os.path.isfile(candidate):
            lark_run_js = candidate
            break
    # 也检查 lark-cli.cmd 同目录（npm 全局安装）
    lark_cli_cmd = shutil.which('lark-cli')
    if not lark_cli_cmd:
        npm_bin = os.path.join(os.path.expandvars(r'%APPDATA%\npm'), 'lark-cli.cmd')
        if os.path.isfile(npm_bin):
            lark_cli_cmd = npm_bin
    if not lark_run_js and lark_cli_cmd:
        lark_dir = os.path.dirname(lark_cli_cmd)
        candidate = os.path.join(lark_dir, 'node_modules', '@larksuite', 'cli', 'scripts', 'run.js')
        if os.path.isfile(candidate):
            lark_run_js = candidate
    return node_exe, lark_run_js


def _send_markdown(text: str, filename: str = 'feishu_report.md') -> str:
    """把 Markdown 内容写盘 + 经 lark-cli 发送到 FEISHU_USER_ID，返回状态字符串。

    从 push_report 抽出，供热点速报与新闻要闻复用同一发送链路。
    """
    user_id = settings.FEISHU_USER_ID
    if not user_id:
        return '未配置 FEISHU_USER_ID，跳过飞书推送'

    # 保存到 logs 目录（方便排查），不污染项目根
    logs_dir = settings.BASE_DIR / 'logs'
    logs_dir.mkdir(exist_ok=True)
    report_path = logs_dir / filename
    report_path.write_text(text, encoding='utf-8')

    node_exe, lark_run_js = _resolve_lark()
    if not node_exe or not lark_run_js:
        return 'node.exe 或 lark-cli 入口脚本未找到，跳过飞书推送'

    # 关键：Windows 上 cmd.exe (.cmd 包装器) 传多行参数会截断换行符。
    # 必须用 node.exe 直接调用 lark-cli 入口脚本；bash 变量保存文件内容。
    errors = []
    bash = shutil.which('bash')
    if bash:
        try:
            node_bash = node_exe.replace('\\', '/')
            lark_bash = lark_run_js.replace('\\', '/')
            report_bash = report_path.as_posix()
            cmd = (
                f'content=$(cat "{report_bash}"); '
                f'"{node_bash}" "{lark_bash}" im +messages-send '
                f'--user-id {user_id} '
                f'--markdown "$content"'
            )
            result = subprocess.run(
                [bash, '-c', cmd],
                capture_output=True, text=True, encoding='utf-8',
                errors='replace', timeout=30,
            )
            if result.returncode == 0:
                return '飞书推送成功'
            errors.append(f'bash: {result.stderr[:200]}')
        except Exception as e:
            errors.append(f'bash: {str(e)[:200]}')

    # 回退：直接传参（可能截断但部分信息仍能送达）
    try:
        result = subprocess.run(
            [node_exe, lark_run_js, 'im', '+messages-send',
             '--user-id', user_id,
             '--markdown', text],
            capture_output=True, text=True, encoding='utf-8',
            errors='replace', timeout=30,
        )
        if result.returncode == 0:
            return '飞书推送成功'
        err_msg = result.stderr[:200] if result.stderr else f'exit {result.returncode}'
        return f'飞书推送失败: {err_msg}'
    except Exception as e:
        err_detail = '; '.join(errors) if errors else str(e)[:200]
        return f'飞书推送失败: {err_detail}'


def push_report() -> str:
    """构建并推送飞书热点速报，返回状态字符串"""
    return _send_markdown(build_report(), 'feishu_report.md')


def build_news_digest_report() -> str:
    """生成飞书每日要闻 Markdown（官方权威新闻）。"""
    from myapp.models import NewsItem
    today_str = datetime.now().strftime('%Y年%m月%d日')
    lines = [f'📰 每日要闻 ({today_str})', '']
    items = NewsItem.objects.filter(is_digest=True) \
        .order_by('-ai_importance', '-heat_score')[:12]
    if not items:
        lines.append('今日暂无要闻。')
    else:
        lines.append('**🏛 官方要闻**')
        for i, n in enumerate(items, 1):
            heat_part = f'  借热 {_format_heat(n.heat_score)}' if n.heat_score else ''
            cluster_part = f'  ({n.cluster_size}篇同题)' if n.cluster_size > 1 else ''
            lines.append(f'{i}. [{n.title}]({n.source_url})  [{n.source_name}]{cluster_part}{heat_part}')
            if n.ai_summary:
                lines.append(f'   > {n.ai_summary[:120]}')
    lines.append('---')
    lines.append('⚡ 官方权威新闻聚合 | 自动采集 + AI 精筛')
    return '\n'.join(lines)


def push_news_digest() -> str:
    """构建并推送飞书每日要闻，返回状态字符串"""
    return _send_markdown(build_news_digest_report(), 'feishu_news_digest.md')
