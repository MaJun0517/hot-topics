"""AI 工具注册 — 类 Claude 审批：read/auto_write 自动；写操作 confirm_write 需对话内确认。"""
from __future__ import annotations

from langchain_core.tools import tool

from myapp.services.ai_agent import tools


@tool
def query_hot_topics(platform: str | None = None, keyword: str | None = None,
                     heat_min: int = 0, days: int | None = None,
                     sort: str = '-heat_score', page: int = 1, page_size: int = 10) -> dict:
    """查询热点文章，支持按平台/关键词/最小热度/最近N天过滤与热度排序。"""
    return tools.query_hot_topics(platform=platform, keyword=keyword, heat_min=heat_min,
                                  days=days, sort=sort, page=page, page_size=page_size)


@tool
def get_rising_topics(days: int = 6, top_n: int = 20) -> dict:
    """识别上升话题：新上榜或最近热度快速升温的热点。days=回看窗口（天），识别最近 N 天内新上榜/升温的话题。"""
    return tools.get_rising_topics(days=days, top_n=top_n)


@tool
def get_news_digest(top_n: int = 12) -> dict:
    """获取今日要闻：AI 精筛的资讯（RSS/新闻），按重要度排序。"""
    return tools.get_news_digest(top_n=top_n)


@tool
def query_news(keyword: str | None = None, source: str | None = None, days: int | None = None,
               sort: str = '-ai_importance', page: int = 1, page_size: int = 10) -> dict:
    """查询资讯流（RSS/新闻），支持按关键词/来源/最近N天过滤与重要度排序。"""
    return tools.query_news(keyword=keyword, source=source, days=days,
                            sort=sort, page=page, page_size=page_size)


@tool
def get_collection_status() -> dict:
    """读取各数据源最近采集状态与健康度。"""
    return tools.get_collection_status()


@tool
def get_trend_overview(platform: str | None = None) -> dict:
    """获取跨平台 AI 趋势概览：关键词云、情感分布、趋势摘要。"""
    from myapp.services.trends import trend_overview
    return trend_overview(platform)


@tool
def trigger_refresh() -> dict:
    """一键刷新：采集 → 新闻漏斗 → AI 分析（不推送飞书，推送需单独工具）。"""
    return tools.trigger_refresh()


@tool
def push_feishu(report_type: str = 'report', recipient: str | None = None,
                recipient_type: str = 'user') -> dict:
    """推送飞书交互卡片。report_type=report(热点速报)/digest(每日要闻)；recipient 为 ou_xxx(用户) 或 oc_xxx(群)；recipient_type=user/chat；留空 recipient 走默认配置(FEISHU_USER_ID/FEISHU_CHAT_ID)。"""
    return tools.push_feishu(report_type, recipient, recipient_type)


@tool
def web_lookup(url: str, max_chars: int = 6000) -> dict:
    """抓取指定网页并返回正文文本（Jina Reader），供调研外部链接使用。"""
    return tools.web_lookup(url, max_chars)


@tool
def platform_search(platform: str, keyword: str, limit: int = 5) -> dict:
    """在指定平台搜索内容（bilibili / v2ex），供创作调研。"""
    return tools.platform_search(platform, keyword, limit)


@tool
def rss_read(feed_url: str, limit: int = 10) -> dict:
    """读取 RSS/Atom 订阅源最新条目。"""
    return tools.rss_read(feed_url, limit)


@tool
def generate_chart(prompt: str) -> dict:
    """生成 ECharts 图表 option（严格白名单校验防注入），返回 {_chart: {title, type, option}}。"""
    from myapp.services.ai_agent.chart import generate_chart as _generate_chart
    return _generate_chart(prompt)


@tool
def export_report(format: str, platform: str | None = None, top_n: int = 50) -> dict:
    """导出热点报告 Excel 文件，返回 {_report: {format, total, filename, download_url}}。format=文件格式（目前仅 excel），platform=平台 slug 过滤，top_n=取前 N 条（默认 50）。"""
    from myapp.services.ai_agent.report import export_report as _export_report
    return _export_report(format=format, platform=platform, top_n=top_n)


@tool
def semantic_search(query: str, top_n: int = 10, source: str = 'all') -> dict:
    """语义检索历史热点与资讯（按语义相关度，返回项带 distance，越小越相关），适合找相似选题、历史同类事件复盘。source=all/hot/news。"""
    return tools.semantic_search(query=query, top_n=top_n, source=source)


_TOOL_SPECS = {
    'query_hot_topics': 'read',
    'get_rising_topics': 'read',
    'get_news_digest': 'read',          # 资讯：今日要闻
    'query_news': 'read',               # 资讯：资讯流查询
    'get_collection_status': 'read',
    'get_trend_overview': 'read',
    'trigger_refresh': 'confirm_write',   # 写：刷新采集+推送 → 需确认
    'push_feishu': 'confirm_write',       # 写：外发飞书 → 需确认
    'web_lookup': 'read',                 # 调研：抓网页正文
    'platform_search': 'read',            # 调研：平台搜索
    'rss_read': 'read',                   # 调研：RSS/Atom 读取
    'generate_chart': 'read',             # 图表：ECharts 白名单校验
    'export_report': 'confirm_write',     # 写：导出 Excel 报告文件 → 需确认
    'semantic_search': 'read',            # 语义检索：历史相似内容（只读）
}

TOOLS = [query_hot_topics, get_rising_topics, get_news_digest, query_news,
         get_collection_status, get_trend_overview,
         trigger_refresh, push_feishu, web_lookup, platform_search, rss_read, generate_chart,
         export_report, semantic_search]

TOOLS_BY_NAME = {t.name: t for t in TOOLS}


def get_tool(name: str):
    return TOOLS_BY_NAME.get(name)


def get_tool_risk(name: str) -> str:
    # fail-closed：未登记的工具默认按写操作要求确认（新增写工具漏登记时不会静默执行）
    return _TOOL_SPECS.get(name, 'confirm_write')
