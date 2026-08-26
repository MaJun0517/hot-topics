"""采集后端公共基础设施 — 统一输出模型 + 共享解析工具 + 限速/重试。

四个后端（Agent-Reach / AnySearch / Crawl4AI / Firecrawl）都返回 `CollectedItem`，
上层通过 `run_source()` 按源的后端链路由，不感知具体后端差异。
"""
from __future__ import annotations

import re
import time
import random
from dataclasses import dataclass
from datetime import datetime

import httpx
from django.conf import settings


@dataclass
class CollectedItem:
    title: str
    url: str
    heat_score: int = 0
    content: str = ''
    hot_level: int = 0
    published_at: datetime | None = None
    cover_image: str | None = None


# ---- og:image 尽力抓取 ----

_OG_IMAGE_RE = re.compile(
    r'<meta[^>]+(?:property|name)=["\']og:image["\'][^>]+content=["\']([^"\']+)["\']',
    re.IGNORECASE,
)


def fetch_og_image(url: str, timeout: float = 2.5) -> str | None:
    """尽力而为抓取页面的 og:image；任何失败返回 None，绝不上抛。"""
    try:
        resp = httpx.get(
            url, timeout=timeout, follow_redirects=True,
            headers={'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64)'},
        )
        resp.raise_for_status()
        if 'text/html' not in resp.headers.get('content-type', ''):
            return None
        m = _OG_IMAGE_RE.search(resp.text)
        return m.group(1) if m else None
    except Exception:
        return None


# ---- 通用解析工具 ----

def parse_liked_count(val) -> int:
    """解析点赞数（'4万' / 12345）"""
    if isinstance(val, (int, float)):
        return int(val)
    if isinstance(val, str):
        m = re.match(r'([\d.]+)\s*万', val)
        if m:
            return int(float(m.group(1)) * 10000)
        try:
            return int(val)
        except ValueError:
            pass
    return 0


def extract_heat_num(text: str) -> int:
    """从文本提取热度数值（兼容 '12.5万' / '52341 热度'）"""
    m = re.search(r'([\d,]+\.?\d*)\s*万', text)
    if m:
        try:
            return int(float(m.group(1).replace(',', '')) * 10000)
        except ValueError:
            pass
    m = re.search(r'([\d,]+)\s*热度', text)
    if m:
        try:
            return int(m.group(1).replace(',', ''))
        except ValueError:
            pass
    return 0


# ---- 限速与重试 ----

class RateLimiter:
    """每后端最小间隔限速，带随机抖动弱化机器人特征。"""

    def __init__(self, min_interval: float, jitter: float = 0.2):
        self.min_interval = min_interval
        self.jitter = jitter
        self._last: float = 0.0

    def wait(self) -> None:
        now = time.monotonic()
        elapsed = now - self._last
        delay = self.min_interval * (1 + random.uniform(0, self.jitter))
        if elapsed < delay:
            time.sleep(delay - elapsed)
        self._last = time.monotonic()


# ---- 每后端限速注册表（接线 COLLECT_MIN_INTERVAL_SECONDS）----

_RATE_LIMITERS: dict[str, RateLimiter] = {}


def get_rate_limiter(name: str) -> RateLimiter:
    """按后端名惰性获取（并复用）限速器；min_interval 来自设置。

    同一后端的多次调用共享一个限速器，跨源也生效（限速是后端维度的）。
    min_interval <= 0 时 `wait()` 不 sleep（测试环境置 0 跳过）。
    """
    limiter = _RATE_LIMITERS.get(name)
    if limiter is None:
        limiter = RateLimiter(settings.COLLECT_MIN_INTERVAL_SECONDS)
        _RATE_LIMITERS[name] = limiter
    return limiter


def reset_rate_limiters() -> None:
    """清空限速器注册表（测试用，避免跨测试残留 sleep）。"""
    _RATE_LIMITERS.clear()


def retry_with_backoff(fn, attempts: int = 3, base_delay: float = 1.0):
    """指数退避重试；末次失败向上抛。"""
    for i in range(attempts):
        try:
            return fn()
        except Exception:
            if i == attempts - 1:
                raise
            time.sleep(base_delay * (2 ** i))


# ---- 后端基类 ----

from typing import TYPE_CHECKING
if TYPE_CHECKING:
    from myapp.models import Source


class BaseBackend:
    """后端基类。子类实现 `fetch(source) -> list[CollectedItem]`。"""
    name = 'base'

    def fetch(self, source: 'Source') -> list[CollectedItem]:
        raise NotImplementedError
