"""AI 报告导出 — Excel（openpyxl）。临时文件在 tmp_reports/（gitignore）。"""
from __future__ import annotations

import io
import re
from pathlib import Path

from django.conf import settings
from django.utils import timezone

from myapp.models import HotArticle

REPORT_DIR = Path(__file__).resolve().parent.parent.parent.parent / 'tmp_reports'
_FILENAME_RE = re.compile(r'^[a-zA-Z0-9_\-\.]+\.(xlsx)$')


def _ensure_dir() -> Path:
    REPORT_DIR.mkdir(parents=True, exist_ok=True)
    return REPORT_DIR


def build_workbook(top_articles) -> io.BytesIO:
    from openpyxl import Workbook
    from openpyxl.styles import Font
    wb = Workbook()
    ws = wb.active
    ws.title = '热点速报'
    ws.append(['排名', '平台', '标题', '热度', '热度等级', '关键词', 'URL'])
    for cell in ws[1]:
        cell.font = Font(bold=True)
    for i, a in enumerate(top_articles, 1):
        ws.append([i, a.platform.name, a.title, a.heat_score, a.hot_level,
                   '、'.join(a.ai_keywords or [])[:200], a.source_url])
    buf = io.BytesIO()
    wb.save(buf)
    buf.seek(0)
    return buf


def export_report(format: str, platform: str | None = None, top_n: int = 50) -> dict:
    qs = HotArticle.objects.select_related('platform')
    if platform:
        qs = qs.filter(platform__slug=platform)
    articles = list(qs.order_by('-heat_score')[:int(top_n)])
    fmt = (format or 'excel').lower()
    if fmt != 'excel':
        return {'error': f'暂不支持格式 {fmt}（本阶段仅 Excel）'}
    buf = build_workbook(articles)
    _ensure_dir()
    filename = f'hot_topics_{timezone.now():%Y%m%d_%H%M%S}.xlsx'
    (REPORT_DIR / filename).write_bytes(buf.getvalue())
    return {'_report': {'format': 'excel', 'total': len(articles),
                        'filename': filename, 'download_url': f'/api/ai/reports/download/{filename}/'},
            'report_summary': f'已导出 Excel 报告（{len(articles)} 条）：{filename}，下载链接已生成'}
