"""采集后端池 — 注册表 + 按后端链路由。

每个后端实现 `BaseBackend.fetch(source) -> list[CollectedItem]` 并注册到
`BACKEND_REGISTRY`；`run_source()` 按源的后端链依次尝试，首个非空结果胜出。
"""
from __future__ import annotations

from myapp.services.collectors.base import BaseBackend, CollectedItem, get_rate_limiter
from myapp.services.collectors.anysearch import AnySearchBackend
from myapp.services.collectors.agent_reach import AgentReachBackend
from myapp.services.collectors.crawl4ai import Crawl4AIBackend
from myapp.services.collectors.firecrawl import FirecrawlBackend
from myapp.services.collectors.public_api import PublicApiBackend
from myapp.services.collectors.rsshub import RssHubBackend
from myapp.services.collectors.playwright import PlaywrightBackend
from myapp.models import Source

BACKEND_REGISTRY: dict[str, type[BaseBackend]] = {
    'agent_reach': AgentReachBackend,
    'anysearch': AnySearchBackend,
    'crawl4ai': Crawl4AIBackend,
    'firecrawl': FirecrawlBackend,
    'public_api': PublicApiBackend,
    'rsshub': RssHubBackend,
    'playwright': PlaywrightBackend,
}


def run_source(source: Source) -> tuple[list[CollectedItem], str | None]:
    """按 source.backend_chain 依次尝试后端；返回 (items, error)。

    - 某后端失败（抛异常）→ 记录错误，降级下一后端；
    - 某后端返回空列表 → 视为未命中，降级下一后端；
    - 首个非空结果立即返回 (items, None)。
    """
    last_error: str | None = None
    for backend_name in source.backend_chain or []:
        backend_cls = BACKEND_REGISTRY.get(backend_name)
        if backend_cls is None:
            continue
        backend = backend_cls()
        get_rate_limiter(backend_name).wait()
        try:
            items = backend.fetch(source)
        except Exception as e:  # noqa: BLE001 — 后端错误隔离
            last_error = f'{backend_name}: {e}'
            continue
        if items:
            return items, None
        last_error = last_error or f'{backend_name}: 空结果'
    return [], last_error
