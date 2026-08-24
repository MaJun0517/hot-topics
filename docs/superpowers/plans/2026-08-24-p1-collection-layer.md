# P1 数据采集层实施计划（四工具后端池）

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 用「源配置 → 四工具后端池路由 → 归一化入库」替换 `SCRAPER_REGISTRY` 与 6 个手写抓取器，并加入趋势轨迹（`first_seen_at` + `HeatSnapshot`）与上升话题识别，保留手动刷新入口。

**Architecture:** 新增 `Source`（源配置：类型/平台/参数/后端链）与 `HeatSnapshot` 模型；`myapp/services/collectors/` 提供统一 `CollectedItem` + 后端注册表 + `run_source()` 路由（按 `backend_chain` 依次尝试、空/失败自动降级、错误隔离、限速重试）；四个后端分别封装 Agent-Reach / AnySearch / Crawl4AI / Firecrawl；`ingest.save_items()` 扩展写入 content/first_seen_at/HeatSnapshot；`fetch_all()` 改为并发跑 Source。删除旧 `scrapers/` 包。

**Tech Stack:** Django 6.0.6 · DRF 3.17.1 · PostgreSQL 18 · httpx · lxml · 现有 AnySearch CLI · Agent-Reach CLI · Crawl4AI（可选自托管）· Firecrawl 云 API

## Global Constraints

- Python 3.13.7 + Django 6.0.6 + DRF 3.17.1 + PostgreSQL 18。
- 配置一律走 `.env`（`SECRET_KEY / DATABASE_URL / AGENT_REACH_CLI / CRAWL4AI_URL / FIRECRAWL_API_KEY / FIRECRAWL_API_URL / COLLECT_*`），源码无硬编码凭据。
- `settings.py` 用 `django-environ` 的 `env` 定义默认值，`settings.AI_LLM_*` 等既有配置保持单一配置源。
- 外部 CLI 工具（Agent-Reach / AnySearch）通过 `subprocess` 调用是**预期行为**；禁止 `subprocess` 重入 Django（`manage.py`）。
- Windows 运行测试：`.venv\Scripts\python.exe manage.py test myapp.tests -v 2`；涉及中文输出用 `-X utf8`。
- 采集器统一返回 `CollectedItem`（`title/url/heat_score/content/hot_level/published_at`）。
- 无周期任务：本阶段仅手动触发（`interval_minutes` 字段预留，不启用）。
- 前端 dev 端口 5175、后端 8000，勿改动。

---

### Task 1: CollectedItem 数据类 + 共享解析/限速工具

**Files:**
- Create: `myapp/services/collectors/__init__.py`（空包，供后续注册表用）
- Create: `myapp/services/collectors/base.py`
- Test: `myapp/tests/test_collectors_base.py`

**Interfaces:**
- Consumes: 无。
- Produces:
  - `@dataclass CollectedItem(title: str, url: str, heat_score: int = 0, content: str = '', hot_level: int = 0, published_at: datetime | None = None)` —— 所有后端的统一输出。
  - `parse_liked_count(val) -> int`、`extract_heat_num(text) -> int` —— 从旧 `scrapers/base.py` 原样迁移。
  - `class RateLimiter(min_interval: float, jitter: float = 0.2)`，`rate_limiter.wait()` 阻塞到距上次调用 ≥ `min_interval * (1 + uniform(0, jitter))`。
  - `retry_with_backoff(fn, attempts=3, base_delay=1.0)` —— 指数退避重试，末次失败向上抛。

- [ ] **Step 1: 写失败测试**

`myapp/tests/test_collectors_base.py`：

```python
"""采集统一数据类与共享工具测试"""
from django.test import TestCase
from myapp.services.collectors.base import (
    CollectedItem, parse_liked_count, extract_heat_num, retry_with_backoff,
)

class CollectedItemTest(TestCase):
    def test_defaults(self):
        item = CollectedItem(title='标题', url='https://x.com/1')
        self.assertEqual(item.heat_score, 0)
        self.assertEqual(item.content, '')
        self.assertEqual(item.hot_level, 0)
        self.assertIsNone(item.published_at)

class ParseLikedCountTest(TestCase):
    def test_wan_string(self):
        self.assertEqual(parse_liked_count('4万'), 40000)

    def test_decimal_wan(self):
        self.assertEqual(parse_liked_count('3.2万'), 32000)

    def test_int_value(self):
        self.assertEqual(parse_liked_count(12345), 12345)

    def test_invalid(self):
        self.assertEqual(parse_liked_count('abc'), 0)

class ExtractHeatNumTest(TestCase):
    def test_wan(self):
        self.assertEqual(extract_heat_num('阅读量 12.5万'), 125000)

    def test_redu(self):
        self.assertEqual(extract_heat_num('52341 热度'), 52341)

    def test_none(self):
        self.assertEqual(extract_heat_num('没有数字'), 0)

class RetryWithBackoffTest(TestCase):
    def test_retries_then_raises(self):
        calls = {'n': 0}
        def boom():
            calls['n'] += 1
            raise RuntimeError('boom')
        with self.assertRaises(RuntimeError):
            retry_with_backoff(boom, attempts=3, base_delay=0)
        self.assertEqual(calls['n'], 3)

    def test_succeeds_on_second(self):
        calls = {'n': 0}
        def flaky():
            calls['n'] += 1
            if calls['n'] < 2:
                raise RuntimeError('once')
            return 'ok'
        self.assertEqual(retry_with_backoff(flaky, attempts=3, base_delay=0), 'ok')
```

- [ ] **Step 2: 运行确认失败**

Run: `.venv\Scripts\python.exe manage.py test myapp.tests.test_collectors_base -v 2`
Expected: FAIL（`ModuleNotFoundError: myapp.services.collectors`）

- [ ] **Step 3: 最小实现**

`myapp/services/collectors/base.py`：

```python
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


@dataclass
class CollectedItem:
    title: str
    url: str
    heat_score: int = 0
    content: str = ''
    hot_level: int = 0
    published_at: datetime | None = None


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


def retry_with_backoff(fn, attempts: int = 3, base_delay: float = 1.0):
    """指数退避重试；末次失败向上抛。"""
    for i in range(attempts):
        try:
            return fn()
        except Exception:
            if i == attempts - 1:
                raise
            time.sleep(base_delay * (2 ** i))
```

`myapp/services/collectors/__init__.py`：

```python
"""采集后端池包。后端注册与 run_source 路由在后续任务加入。"""
```

- [ ] **Step 4: 运行确认通过**

Run: `.venv\Scripts\python.exe manage.py test myapp.tests.test_collectors_base -v 2`
Expected: PASS（10 tests —— 测试代码块含 CollectedItemTest 1 + ParseLikedCountTest 4 + ExtractHeatNumTest 3 + RetryWithBackoffTest 2）

- [ ] **Step 5: 提交**

```bash
git add myapp/services/collectors/base.py myapp/services/collectors/__init__.py myapp/tests/test_collectors_base.py
git commit -m "feat(collect): add CollectedItem dataclass + shared parse/ratelimit/retry helpers"
```

---

### Task 2: Source / HeatSnapshot 模型 + HotArticle.first_seen_at + 迁移

**Files:**
- Modify: `myapp/models.py`
- Create: `myapp/migrations/00XX_auto.py`（运行 `makemigrations` 生成）
- Modify: `myapp/tests/test_models.py`

**Interfaces:**
- Consumes: `Platform`（既有）。
- Produces:
  - `Source`：`name/slug/source_type(HOTLIST_PAGE|AGENT_REACH|KEYWORD_SEARCH|RSS)/platform FK/params JSON/backend_chain JSON/is_active/sort_order/interval_minutes/last_collected_at/last_result JSON`。
  - `HotArticle.first_seen_at: DateTimeField(null=True, blank=True)`。
  - `HeatSnapshot`：`article FK(related_name='heat_snapshots')/heat/captured_at`，`unique(article, captured_at)`，`ordering=['captured_at']`。

- [ ] **Step 1: 写失败测试**

在 `myapp/tests/test_models.py` 追加：

```python
from django.db import IntegrityError
from myapp.models import Source, HeatSnapshot

class SourceModelTest(TestCase):
    def setUp(self):
        from myapp.models import Platform
        self.p = Platform.objects.create(name='微博', slug='weibo', color='#111', icon='1')

    def test_create_hotlist_source(self):
        s = Source.objects.create(
            name='微博热搜', slug='weibo-hot',
            source_type=Source.SourceType.HOTLIST_PAGE,
            platform=self.p,
            params={'url': 'https://s.weibo.com/top/summary'},
            backend_chain=['crawl4ai', 'firecrawl'],
        )
        self.assertEqual(s.source_type, 'hotlist_page')
        self.assertEqual(s.backend_chain, ['crawl4ai', 'firecrawl'])
        self.assertTrue(s.is_active)
        self.assertEqual(s.interval_minutes, 0)

class HeatSnapshotTest(TestCase):
    def setUp(self):
        from myapp.models import Platform, HotArticle
        self.p = Platform.objects.create(name='微博', slug='weibo', color='#111', icon='1')
        self.a = HotArticle.objects.create(
            title='话题', summary='s', source_url='https://x.com/1',
            platform=self.p, heat_score=100, published_at='2026-06-18T10:00:00Z',
        )

    def test_unique_article_captured(self):
        HeatSnapshot.objects.create(article=self.a, heat=100, captured_at='2026-06-18T12:00:00Z')
        with self.assertRaises(IntegrityError):
            HeatSnapshot.objects.create(article=self.a, heat=200, captured_at='2026-06-18T12:00:00Z')

    def test_first_seen_default(self):
        self.assertIsNone(self.a.first_seen_at)
```

- [ ] **Step 2: 运行确认失败**

Run: `.venv\Scripts\python.exe manage.py test myapp.tests.test_models -v 2`
Expected: FAIL（`ImportError: cannot import name 'Source'`）

- [ ] **Step 3: 实现模型**

在 `myapp/models.py` 追加（保留既有 `Platform` / `HotArticle`，仅给 `HotArticle` 加字段）：

```python
class Source(models.Model):
    class SourceType(models.TextChoices):
        HOTLIST_PAGE = 'hotlist_page', '热榜页'
        AGENT_REACH = 'agent_reach', 'Agent-Reach 平台'
        KEYWORD_SEARCH = 'keyword_search', '关键词检索'
        RSS = 'rss', 'RSS'

    name = models.CharField(max_length=100, verbose_name='源名称')
    slug = models.SlugField(unique=True, verbose_name='URL标识')
    source_type = models.CharField(
        max_length=20, choices=SourceType.choices, verbose_name='源类型',
    )
    platform = models.ForeignKey(
        Platform, on_delete=models.CASCADE, related_name='sources', verbose_name='展示平台',
    )
    params = models.JSONField(default=dict, blank=True, verbose_name='参数')
    backend_chain = models.JSONField(default=list, blank=True, verbose_name='后端链优先级')
    is_active = models.BooleanField(default=True, verbose_name='启用')
    sort_order = models.IntegerField(default=0, verbose_name='排序')
    interval_minutes = models.IntegerField(
        default=0, verbose_name='周期间隔(分钟)',
        help_text='周期任务间隔，预留字段，首版不启用（0=仅手动）',
    )
    last_collected_at = models.DateTimeField(null=True, blank=True, verbose_name='上次采集时间')
    last_result = models.JSONField(default=dict, blank=True, verbose_name='上次采集结果')

    class Meta:
        ordering = ['sort_order', 'id']
        verbose_name = '数据源'
        verbose_name_plural = '数据源'

    def __str__(self):
        return self.name


class HeatSnapshot(models.Model):
    article = models.ForeignKey(
        HotArticle, on_delete=models.CASCADE, related_name='heat_snapshots',
        verbose_name='热点文章',
    )
    heat = models.IntegerField(default=0, verbose_name='热度值')
    captured_at = models.DateTimeField(verbose_name='采样时间')

    class Meta:
        ordering = ['captured_at']
        constraints = [
            models.UniqueConstraint(
                fields=['article', 'captured_at'], name='uniq_article_captured_at',
            ),
        ]
        verbose_name = '热度快照'
        verbose_name_plural = '热度快照'

    def __str__(self):
        return f'{self.article_id}@{self.captured_at}'
```

在 `HotArticle` 追加字段（现有字段之后）：

```python
    first_seen_at = models.DateTimeField(null=True, blank=True, verbose_name='首次上榜时间')
```

运行迁移生成：

```bash
.venv\Scripts\python.exe -X utf8 manage.py makemigrations myapp
.venv\Scripts\python.exe -X utf8 manage.py migrate
```

- [ ] **Step 4: 运行确认通过**

Run: `.venv\Scripts\python.exe manage.py test myapp.tests.test_models -v 2`
Expected: PASS（新增 3 tests）

- [ ] **Step 5: 提交**

```bash
git add myapp/models.py myapp/migrations/ myapp/tests/test_models.py
git commit -m "feat(collect): add Source & HeatSnapshot models, HotArticle.first_seen_at"
```

---

### Task 3: 后端注册表 + run_source 路由

**Files:**
- Modify: `myapp/services/collectors/__init__.py`
- Modify: `myapp/services/collectors/base.py`（加 `BaseBackend`）
- Test: `myapp/tests/test_collectors_router.py`

**Interfaces:**
- Consumes: `Source`（Task 2）、`CollectedItem`（Task 1）。
- Produces:
  - `class BaseBackend`（`name: str`，`fetch(source) -> list[CollectedItem]`）。
  - `BACKEND_REGISTRY: dict[str, type[BaseBackend]]`（后续任务注册 4 个后端）。
  - `run_source(source) -> tuple[list[CollectedItem], str | None]` —— 按 `source.backend_chain` 依次调用已注册后端；首个非空结果返回 `(items, None)`；全部失败/空返回 `([], last_error)`（last_error 可能为 None 表示全部后端不可用但未抛错）。

- [ ] **Step 1: 写失败测试**

`myapp/tests/test_collectors_router.py`：

```python
"""后端路由与回退测试"""
from django.test import TestCase
from myapp.models import Platform, Source
from myapp.services.collectors import run_source
from myapp.services.collectors.base import BaseBackend, CollectedItem


class _AlwaysItemsBackend(BaseBackend):
    name = 'always_items'
    def fetch(self, source):
        return [CollectedItem(title='a', url='https://x.com/a')]


class _AlwaysEmptyBackend(BaseBackend):
    name = 'always_empty'
    def fetch(self, source):
        return []


class _AlwaysErrorBackend(BaseBackend):
    name = 'always_error'
    def fetch(self, source):
        raise RuntimeError('backend down')


class RouterTest(TestCase):
    def setUp(self):
        self.p = Platform.objects.create(name='微博', slug='weibo', color='#111', icon='1')
        # 注册表是模块级 dict，测试里直接注入探针后端
        from myapp.services import collectors
        collectors.BACKEND_REGISTRY['_always_items'] = _AlwaysItemsBackend
        collectors.BACKEND_REGISTRY['_always_empty'] = _AlwaysEmptyBackend
        collectors.BACKEND_REGISTRY['_always_error'] = _AlwaysErrorBackend
        self.addCleanup(lambda: collectors.BACKEND_REGISTRY.pop('_always_items', None))
        self.addCleanup(lambda: collectors.BACKEND_REGISTRY.pop('_always_empty', None))
        self.addCleanup(lambda: collectors.BACKEND_REGISTRY.pop('_always_error', None))

    def _source(self, chain):
        return Source.objects.create(
            name='s', slug='s', source_type=Source.SourceType.HOTLIST_PAGE,
            platform=self.p, backend_chain=chain,
        )

    def test_first_backend_wins(self):
        items, err = run_source(self._source(['_always_items']))
        self.assertEqual(len(items), 1)
        self.assertIsNone(err)

    def test_falls_back_on_empty(self):
        items, err = run_source(self._source(['_always_empty', '_always_items']))
        self.assertEqual(len(items), 1)

    def test_falls_back_on_error(self):
        items, err = run_source(self._source(['_always_error', '_always_items']))
        self.assertEqual(len(items), 1)
        self.assertIsNone(err)

    def test_all_fail_returns_error(self):
        items, err = run_source(self._source(['_always_error', '_always_empty']))
        self.assertEqual(items, [])
        self.assertIsNotNone(err)

    def test_unregistered_backend_skipped(self):
        items, err = run_source(self._source(['no_such_backend', '_always_items']))
        self.assertEqual(len(items), 1)
```

- [ ] **Step 2: 运行确认失败**

Run: `.venv\Scripts\python.exe manage.py test myapp.tests.test_collectors_router -v 2`
Expected: FAIL（`cannot import name 'run_source'`）

- [ ] **Step 3: 实现**

`base.py` 追加：

```python
from typing import TYPE_CHECKING
if TYPE_CHECKING:
    from myapp.models import Source


class BaseBackend:
    """后端基类。子类实现 `fetch(source) -> list[CollectedItem]`。"""
    name = 'base'

    def fetch(self, source: 'Source') -> list[CollectedItem]:
        raise NotImplementedError
```

`myapp/services/collectors/__init__.py` 重写：

```python
"""采集后端池 — 注册表 + 按后端链路由。

每个后端实现 `BaseBackend.fetch(source) -> list[CollectedItem]` 并注册到
`BACKEND_REGISTRY`；`run_source()` 按源的后端链依次尝试，首个非空结果胜出。
"""
from __future__ import annotations

from myapp.services.collectors.base import BaseBackend, CollectedItem
from myapp.models import Source

BACKEND_REGISTRY: dict[str, type[BaseBackend]] = {}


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
        try:
            items = backend.fetch(source)
        except Exception as e:  # noqa: BLE001 — 后端错误隔离
            last_error = f'{backend_name}: {e}'
            continue
        if items:
            return items, None
        last_error = last_error or f'{backend_name}: 空结果'
    return [], last_error
```

- [ ] **Step 4: 运行确认通过**

Run: `.venv\Scripts\python.exe manage.py test myapp.tests.test_collectors_router -v 2`
Expected: PASS（5 tests）

- [ ] **Step 5: 提交**

```bash
git add myapp/services/collectors/ myapp/tests/test_collectors_router.py
git commit -m "feat(collect): add backend registry + run_source routing with fallback & isolation"
```

---

### Task 4: AnySearch 后端（复用现有 CLI 兜底）

**Files:**
- Create: `myapp/services/collectors/anysearch.py`
- Modify: `myapp/services/collectors/__init__.py`（注册 `anysearch`）
- Test: `myapp/tests/test_collectors_anysearch.py`

**Interfaces:**
- Consumes: `CollectedItem`（Task 1）、`BaseBackend`/`BACKEND_REGISTRY`（Task 3）、`Source`（Task 2）、`settings.ANYSEARCH_CLI`（既有）。
- Produces:
  - `anysearch_fallback(query, domain='general', sub_domain='general.general', params=None, max_results=8) -> list[CollectedItem]`（从旧 `scrapers/base.py` 迁移并改返回类型）。
  - `parse_anysearch_output(text) -> list[CollectedItem]`（迁移）。
  - `class AnySearchBackend(BaseBackend)`，`name='anysearch'`，读 `source.params['query']`。

- [ ] **Step 1: 写失败测试**

`myapp/tests/test_collectors_anysearch.py`：

```python
"""AnySearch 后端测试（mock 子进程）"""
from unittest.mock import patch
from django.test import TestCase
from myapp.models import Platform, Source
from myapp.services.collectors.anysearch import parse_anysearch_output, AnySearchBackend


class ParseAnysearchOutputTest(TestCase):
    def test_single_result(self):
        text = """## 搜索结果
### 1. 测试标题
- **URL**: https://example.com/article
- 这是摘要内容
- 更多描述 12万热度
"""
        items = parse_anysearch_output(text)
        self.assertEqual(len(items), 1)
        self.assertEqual(items[0].title, '测试标题')
        self.assertEqual(items[0].url, 'https://example.com/article')
        self.assertGreater(items[0].heat_score, 0)

    def test_no_url_skipped(self):
        items = parse_anysearch_output('### 1. 无链接标题\n- 只有摘要\n')
        self.assertEqual(len(items), 0)


class AnySearchBackendTest(TestCase):
    def setUp(self):
        self.p = Platform.objects.create(name='兜底', slug='fallback', color='#111', icon='1')

    def test_fetch_with_query(self):
        source = Source.objects.create(
            name='检索', slug='kw', source_type=Source.SourceType.KEYWORD_SEARCH,
            platform=self.p, params={'query': '今日热点'}, backend_chain=['anysearch'],
        )
        fake = type('R', (), {'returncode': 0, 'stdout': '### 1. 标题A\n- **URL**: https://x.com/a\n- 摘要\n'})
        with patch('myapp.services.collectors.anysearch.subprocess.run',
                   return_value=fake()) as m:
            items = AnySearchBackend().fetch(source)
        self.assertEqual(len(items), 1)
        self.assertEqual(items[0].title, '标题A')
        m.assert_called_once()

    def test_no_query_returns_empty(self):
        source = Source.objects.create(
            name='空', slug='empty', source_type=Source.SourceType.KEYWORD_SEARCH,
            platform=self.p, params={}, backend_chain=['anysearch'],
        )
        self.assertEqual(AnySearchBackend().fetch(source), [])
```

- [ ] **Step 2: 运行确认失败**

Run: `.venv\Scripts\python.exe manage.py test myapp.tests.test_collectors_anysearch -v 2`
Expected: FAIL（`ModuleNotFoundError`）

- [ ] **Step 3: 实现**

`myapp/services/collectors/anysearch.py`：

```python
"""AnySearch 后端 — 关键词批量检索 + 全文提取（CLI）。

复用项目既有 AnySearch CLI（settings.ANYSEARCH_CLI）。
"""
from __future__ import annotations

import re
import subprocess
import sys
from pathlib import Path

from django.conf import settings

from myapp.services.collectors.base import BaseBackend, CollectedItem, extract_heat_num


def anysearch_fallback(
    query: str,
    domain: str = 'general',
    sub_domain: str = 'general.general',
    params: dict | None = None,
    max_results: int = 8,
) -> list[CollectedItem]:
    """调用 AnySearch CLI 搜索，解析为 CollectedItem 列表。"""
    cli = settings.ANYSEARCH_CLI
    if not cli or not Path(cli).is_file():
        return []

    cmd = [sys.executable, cli, 'search', query, '--max_results', str(max_results),
           '--domain', domain, '--sub_domain', sub_domain]
    if params:
        cmd += ['--sdp', ','.join(f'{k}={v}' for k, v in params.items())]

    try:
        result = subprocess.run(
            cmd, capture_output=True, text=True, timeout=60,
            encoding='utf-8', errors='replace',
        )
    except (FileNotFoundError, subprocess.TimeoutExpired):
        return []
    if result.returncode != 0:
        return []
    return parse_anysearch_output(result.stdout)


def parse_anysearch_output(text: str) -> list[CollectedItem]:
    """解析 AnySearch Markdown 输出。"""
    items: list[CollectedItem] = []
    # (?:\n|^) 兼容结果块位于文本开头（无前导换行）的情况 —— 计划原始代码只匹配 \n，已被实现修正
    blocks = re.split(r'(?:\n|^)###\s+\d+\.\s*', text)
    for block in blocks:
        if not block.strip() or block.strip().startswith('##'):
            continue
        lines = block.strip().split('\n')
        title = lines[0].strip() if lines else ''
        url = ''
        snippet_parts: list[str] = []
        for line in lines[1:]:
            s = line.strip()
            m = re.match(r'-\s*\*\*URL\*\*\s*:\s*(.+)', s, re.IGNORECASE)
            if m:
                url = m.group(1).strip()
                continue
            if s.startswith('!['):
                continue
            if s.startswith('-'):
                snippet_parts.append(s.lstrip('-').strip())
        if title and url:
            items.append(CollectedItem(
                title=title[:200],
                url=url,
                heat_score=extract_heat_num('；'.join(snippet_parts)),
                content='；'.join(snippet_parts),
            ))
    return items


class AnySearchBackend(BaseBackend):
    name = 'anysearch'

    def fetch(self, source) -> list[CollectedItem]:
        query = (source.params or {}).get('query', '')
        if not query:
            return []
        domain = (source.params or {}).get('domain', 'general')
        sub_domain = (source.params or {}).get('sub_domain', 'general.general')
        return anysearch_fallback(query, domain=domain, sub_domain=sub_domain)
```

`myapp/services/collectors/__init__.py` 注册：

```python
from myapp.services.collectors.anysearch import AnySearchBackend

BACKEND_REGISTRY['anysearch'] = AnySearchBackend
```

- [ ] **Step 4: 运行确认通过**

Run: `.venv\Scripts\python.exe manage.py test myapp.tests.test_collectors_anysearch -v 2`
Expected: PASS（4 tests —— ParseAnysearchOutputTest 2 + AnySearchBackendTest 2）

- [ ] **Step 5: 提交**

```bash
git add myapp/services/collectors/anysearch.py myapp/services/collectors/__init__.py myapp/tests/test_collectors_anysearch.py
git commit -m "feat(collect): add AnySearch backend reusing existing CLI fallback"
```

---

### Task 5: 热榜页解析器（微博/百度/头条/知乎）

**Files:**
- Create: `myapp/services/collectors/hotlist_parsers.py`
- Test: `myapp/tests/test_hotlist_parsers.py`

**Interfaces:**
- Consumes: `CollectedItem`（Task 1）、`extract_heat_num`（Task 1）。
- Produces:
  - `iter_ranked_rows(text) -> Iterator[tuple[int, str, int]]`（行级通用解析：`N. 标题  <热度>` / 多空格分隔）。
  - `get_hotlist_parser(slug) -> Callable[[str], list[CollectedItem]]` 或 `None`。
  - 四个解析器：`parse_weibo_hotlist(md)`、`parse_baidu_hotlist(md)`、`parse_toutiao_hotlist(md)`、`parse_zhihu_hotlist(md)`，各自用 `iter_ranked_rows` 归一化并构造带搜索链接 URL 的 `CollectedItem`。

> 说明：热榜页具体结构随 P1 数据质量验证阶段细化（规格 §11）；本任务先建立解析框架 + 初始解析器 + 代表性 fixture，验证阶段对真实页面调 `iter_ranked_rows` 的正则即可。

- [ ] **Step 1: 写失败测试**

`myapp/tests/test_hotlist_parsers.py`：

```python
"""热榜页解析器测试"""
from django.test import TestCase
from myapp.services.collectors.hotlist_parsers import (
    get_hotlist_parser, parse_weibo_hotlist, parse_baidu_hotlist,
)

WEIBO_MD = """# 微博热搜
1. 测试话题一  1234567
2. 测试话题二  890123
3. 无热度话题
"""
BAIDU_MD = """# 百度实时热搜
1. 百度话题一  12.5万
2. 百度话题二  3万
"""


class IterRankedRowsTest(TestCase):
    def test_weibo(self):
        items = parse_weibo_hotlist(WEIBO_MD)
        self.assertEqual(len(items), 2)          # 第3行无热度 → 跳过（只保留正热度行）
        self.assertEqual(items[0].title, '测试话题一')
        self.assertEqual(items[0].heat_score, 1234567)
        self.assertIn('s.weibo.com', items[0].url)

    def test_baidu_wan(self):
        items = parse_baidu_hotlist(BAIDU_MD)
        self.assertEqual(items[0].heat_score, 125000)
        self.assertIn('baidu.com', items[0].url)

    def test_parser_registry(self):
        self.assertIsNotNone(get_hotlist_parser('weibo-hot'))
        self.assertIsNone(get_hotlist_parser('no-such'))
```

- [ ] **Step 2: 运行确认失败**

Run: `.venv\Scripts\python.exe manage.py test myapp.tests.test_hotlist_parsers -v 2`
Expected: FAIL（`ModuleNotFoundError`）

- [ ] **Step 3: 实现**

`myapp/services/collectors/hotlist_parsers.py`：

```python
"""热榜页解析器 — 把渲染后的 Markdown/文本解析为 CollectedItem 列表。

设计目标：`iter_ranked_rows` 提供稳定的行级解析（`N. 标题  <热度>`，
标题与热度用 2+ 空格或制表符分隔），各平台解析器在其上做 URL 构造与
热度单位归一化。真实页面结构在 P1 验证阶段细化。
"""
from __future__ import annotations

import re
from urllib.parse import quote

from myapp.services.collectors.base import CollectedItem, extract_heat_num

_RANK_RE = re.compile(r'^(\d{1,4})\s*[\.、．.）\)]\s*(.+)$')


def iter_ranked_rows(text: str):
    """从文本中逐行提取 (rank, title, heat)。跳过标题行与空行。"""
    for raw in text.splitlines():
        line = raw.strip()
        if not line or line.startswith(('#', '|', '>')):
            continue
        m = _RANK_RE.match(line)
        if not m:
            continue
        rest = m.group(2).strip()
        parts = re.split(r'\s{2,}|\t', rest)
        title = parts[0].strip()
        if not title:
            continue
        heat = 0
        for token in parts[1:]:
            h = extract_heat_num(token.strip())
            if h == 0:
                # 裸整数热度回退（真实微博热搜为裸整数，如 1234567）
                try:
                    h = int(token.strip().replace(',', ''))
                except ValueError:
                    h = 0
            if h > 0:
                heat = h
                break
        if heat <= 0:
            # 无正热度行跳过（热榜条目热度是核心信号；热度格式覆盖在 P1 验证阶段细化）
            continue
        yield int(m.group(1)), title, heat


def _build_items(rows, search_url_fn) -> list[CollectedItem]:
    items = []
    for _, title, heat in rows:
        items.append(CollectedItem(
            title=title[:200],
            url=search_url_fn(title),
            heat_score=heat,
            content='',
        ))
    return items


def parse_weibo_hotlist(md: str) -> list[CollectedItem]:
    return _build_items(
        iter_ranked_rows(md),
        lambda t: f'https://s.weibo.com/weibo?q={quote(t)}',
    )


def parse_baidu_hotlist(md: str) -> list[CollectedItem]:
    return _build_items(
        iter_ranked_rows(md),
        lambda t: f'https://www.baidu.com/s?wd={quote(t)}',
    )


def parse_toutiao_hotlist(md: str) -> list[CollectedItem]:
    return _build_items(
        iter_ranked_rows(md),
        lambda t: f'https://so.toutiao.com/search?keyword={quote(t)}',
    )


def parse_zhihu_hotlist(md: str) -> list[CollectedItem]:
    return _build_items(
        iter_ranked_rows(md),
        lambda t: f'https://www.zhihu.com/search?type=content&q={quote(t)}',
    )


_PARSERS = {
    'weibo-hot': parse_weibo_hotlist,
    'baidu-hot': parse_baidu_hotlist,
    'toutiao-hot': parse_toutiao_hotlist,
    'zhihu-hot': parse_zhihu_hotlist,
}


def get_hotlist_parser(slug: str):
    """按源 slug 返回解析器；未注册返回 None。"""
    return _PARSERS.get(slug)
```

- [ ] **Step 4: 运行确认通过**

Run: `.venv\Scripts\python.exe manage.py test myapp.tests.test_hotlist_parsers -v 2`
Expected: PASS（3 tests）

- [ ] **Step 5: 提交**

```bash
git add myapp/services/collectors/hotlist_parsers.py myapp/tests/test_hotlist_parsers.py
git commit -m "feat(collect): add hotlist page parsers (weibo/baidu/toutiao/zhihu)"
```

---

### Task 6: Crawl4AI 后端（渲染 → 解析）

**Files:**
- Create: `myapp/services/collectors/crawl4ai.py`
- Modify: `myapp/services/collectors/__init__.py`（注册 `crawl4ai`）
- Test: `myapp/tests/test_collectors_crawl4ai.py`

**Interfaces:**
- Consumes: `settings.CRAWL4AI_URL`（空 = 退化为直连 HTML）、`get_hotlist_parser`（Task 5）、`CollectedItem`。
- Produces:
  - `crawl4ai_render(url, timeout=30) -> str | None`（POST `{CRAWL4AI_URL}/crawl` 返回 markdown；URL 未配置时回退 `httpx.get` + lxml 去标签文本）。
  - `class Crawl4AIBackend(BaseBackend)`，`name='crawl4ai'`，读 `source.params['url']`，用 `get_hotlist_parser(source.slug)` 解析。
- 注意：需在 `settings.py` 增加 `CRAWL4AI_URL`（默认 `''`）。本任务顺带补 `.env.example`。

- [ ] **Step 1: 写失败测试**

`myapp/tests/test_collectors_crawl4ai.py`：

```python
"""Crawl4AI 后端测试（mock HTTP）"""
from unittest.mock import patch
from django.test import TestCase, override_settings
from myapp.models import Platform, Source
from myapp.services.collectors.crawl4ai import Crawl4AIBackend

MD = """# 微博热搜
1. 渲染后话题  888888
"""


@override_settings(CRAWL4AI_URL='http://localhost:11235')
class Crawl4AIBackendTest(TestCase):
    def setUp(self):
        self.p = Platform.objects.create(name='微博', slug='weibo', color='#111', icon='1')

    def test_render_then_parse(self):
        source = Source.objects.create(
            name='微博热搜', slug='weibo-hot', source_type=Source.SourceType.HOTLIST_PAGE,
            platform=self.p, params={'url': 'https://s.weibo.com/top/summary'},
            backend_chain=['crawl4ai'],
        )
        fake_resp = type('R', (), {'status_code': 200, 'json': lambda self: {'data': {'markdown': MD}}})
        with patch('myapp.services.collectors.crawl4ai.httpx.post',
                   return_value=fake_resp()) as m:
            items = Crawl4AIBackend().fetch(source)
        self.assertEqual(len(items), 1)
        self.assertEqual(items[0].title, '渲染后话题')
        self.assertEqual(items[0].heat_score, 888888)
        m.assert_called_once()

    def test_no_url_returns_empty(self):
        source = Source.objects.create(
            name='空', slug='empty', source_type=Source.SourceType.HOTLIST_PAGE,
            platform=self.p, params={}, backend_chain=['crawl4ai'],
        )
        self.assertEqual(Crawl4AIBackend().fetch(source), [])


@override_settings(CRAWL4AI_URL='')
class Crawl4AIBackendFallbackTest(TestCase):
    def test_direct_html_when_no_server(self):
        self.p = Platform.objects.create(name='微博', slug='weibo', color='#111', icon='1')
        source = Source.objects.create(
            name='微博热搜', slug='weibo-hot', source_type=Source.SourceType.HOTLIST_PAGE,
            platform=self.p, params={'url': 'https://s.weibo.com/top/summary'},
            backend_chain=['crawl4ai'],
        )
        html = '<html><body>1. 直连话题  666666</body></html>'
        fake_resp = type('R', (), {'text': html, 'raise_for_status': lambda self: None})
        with patch('myapp.services.collectors.crawl4ai.httpx.get',
                   return_value=fake_resp()):
            items = Crawl4AIBackend().fetch(source)
        self.assertEqual(len(items), 1)
        self.assertEqual(items[0].title, '直连话题')
```

- [ ] **Step 2: 运行确认失败**

Run: `.venv\Scripts\python.exe manage.py test myapp.tests.test_collectors_crawl4ai -v 2`
Expected: FAIL（`ModuleNotFoundError`）

- [ ] **Step 3: 实现 + settings**

`myapp/services/collectors/crawl4ai.py`：

```python
"""Crawl4AI 后端 — 自托管渲染抓取（JS 渲染 → Markdown）。

优先调用 `settings.CRAWL4AI_URL`（自托管 crawl4ai 服务）；未配置时退化为
直接 httpx 抓取 HTML + lxml 去标签（覆盖静态页）。
"""
from __future__ import annotations

import re

import httpx
from django.conf import settings

from myapp.services.collectors.base import BaseBackend, CollectedItem
from myapp.services.collectors.hotlist_parsers import get_hotlist_parser


def crawl4ai_render(url: str, timeout: int = 30) -> str | None:
    """返回页面 Markdown 文本；失败返回 None。"""
    if settings.CRAWL4AI_URL:
        try:
            r = httpx.post(
                f'{settings.CRAWL4AI_URL.rstrip("/")}/crawl',
                json={'url': url},
                timeout=timeout,
            )
            if r.status_code == 200:
                return (r.json().get('data') or {}).get('markdown')
            return None
        except httpx.HTTPError:
            return None
    # 直连回退：抓 HTML → lxml 去脚本/样式 → 文本
    try:
        r = httpx.get(url, timeout=timeout, follow_redirects=True)
        r.raise_for_status()
        from lxml import html as lh
        doc = lh.fromstring(r.text)
        for tag in ('script', 'style', 'nav', 'footer', 'header'):
            for el in doc.xpath(f'//{tag}'):
                el.getparent().remove(el)
        text = doc.text_content()
        return re.sub(r'\n{3,}', '\n\n', text)
    except (httpx.HTTPError, Exception):  # noqa: BLE001
        return None


class Crawl4AIBackend(BaseBackend):
    name = 'crawl4ai'

    def fetch(self, source) -> list[CollectedItem]:
        url = (source.params or {}).get('url', '')
        if not url:
            return []
        markdown = crawl4ai_render(url)
        if not markdown:
            return []
        parser = get_hotlist_parser(source.slug)
        if parser is None:
            return []
        return parser(markdown)
```

`settings.py` 追加（在 AnySearch 配置附近）：

```python
    # Crawl4AI 自托管渲染服务（空 = 退化为直连 HTML）
    CRAWL4AI_URL=(str, ''),
```

以及模块级 `CRAWL4AI_URL = env('CRAWL4AI_URL')`。

`.env.example` 追加：

```
# Crawl4AI 自托管渲染服务（可选，空则直连抓 HTML）
CRAWL4AI_URL=
```

`myapp/services/collectors/__init__.py` 注册：

```python
from myapp.services.collectors.crawl4ai import Crawl4AIBackend
BACKEND_REGISTRY['crawl4ai'] = Crawl4AIBackend
```

> **部署说明（已确认：本地 Docker 容器）**：启动 Crawl4AI 渲染服务（与招投标系统一致，监听 11235）：
> ```bash
> docker run -d -p 11235:11235 --name crawl4ai crawl4ai/crawl4ai:latest
> ```
> 然后在 `.env` 设 `CRAWL4AI_URL=http://localhost:11235`。未启动容器/未配置时后端自动退化为直连 HTML（Task 6 已实现），不会报错。

- [ ] **Step 4: 运行确认通过**

Run: `.venv\Scripts\python.exe manage.py test myapp.tests.test_collectors_crawl4ai -v 2`
Expected: PASS（3 tests）

- [ ] **Step 5: 提交**

```bash
git add myapp/services/collectors/crawl4ai.py myapp/services/collectors/__init__.py myapp/tests/test_collectors_crawl4ai.py myproject/settings.py .env.example
git commit -m "feat(collect): add Crawl4AI backend with direct-HTML fallback"
```

---

### Task 7: Firecrawl 后端（云端兜底）

**Files:**
- Create: `myapp/services/collectors/firecrawl.py`
- Modify: `myapp/services/collectors/__init__.py`（注册 `firecrawl`）
- Test: `myapp/tests/test_collectors_firecrawl.py`

**Interfaces:**
- Consumes: `settings.FIRECRAWL_API_KEY` / `settings.FIRECRAWL_API_URL`、`get_hotlist_parser`（Task 5）。
- Produces: `class FirecrawlBackend(BaseBackend)`，`name='firecrawl'`，POST `{FIRECRAWL_API_URL}/v1/scrape`，取 `data.markdown`，走热榜解析器。
- settings 新增：`FIRECRAWL_API_KEY`（默认 `''`）、`FIRECRAWL_API_URL`（默认 `https://api.firecrawl.dev`）。

- [ ] **Step 1: 写失败测试**

`myapp/tests/test_collectors_firecrawl.py`：

```python
"""Firecrawl 后端测试（mock HTTP）"""
from unittest.mock import patch
from django.test import TestCase, override_settings
from myapp.models import Platform, Source
from myapp.services.collectors.firecrawl import FirecrawlBackend

MD = """# 知乎热榜
1. 云端话题  456789
"""


@override_settings(FIRECRAWL_API_KEY='sk-test')
class FirecrawlBackendTest(TestCase):
    def setUp(self):
        self.p = Platform.objects.create(name='知乎', slug='zhihu', color='#111', icon='1')

    def test_scrape_then_parse(self):
        source = Source.objects.create(
            name='知乎热榜', slug='zhihu-hot', source_type=Source.SourceType.HOTLIST_PAGE,
            platform=self.p, params={'url': 'https://www.zhihu.com/hot'},
            backend_chain=['firecrawl'],
        )
        fake_resp = type('R', (), {'status_code': 200, 'json': lambda self: {'data': {'markdown': MD}}})
        with patch('myapp.services.collectors.firecrawl.httpx.post',
                   return_value=fake_resp()) as m:
            items = FirecrawlBackend().fetch(source)
        self.assertEqual(len(items), 1)
        self.assertEqual(items[0].title, '云端话题')
        m.assert_called_once()
        # 请求带 Authorization
        call_kwargs = m.call_args.kwargs
        self.assertEqual(call_kwargs['headers']['Authorization'], 'Bearer sk-test')

    def test_no_key_returns_empty(self):
        source = Source.objects.create(
            name='知乎热榜', slug='zhihu-hot', source_type=Source.SourceType.HOTLIST_PAGE,
            platform=self.p, params={'url': 'https://www.zhihu.com/hot'},
            backend_chain=['firecrawl'],
        )
        with override_settings(FIRECRAWL_API_KEY=''):
            self.assertEqual(FirecrawlBackend().fetch(source), [])
```

- [ ] **Step 2: 运行确认失败**

Run: `.venv\Scripts\python.exe manage.py test myapp.tests.test_collectors_firecrawl -v 2`
Expected: FAIL（`ModuleNotFoundError`）

- [ ] **Step 3: 实现 + settings**

`myapp/services/collectors/firecrawl.py`：

```python
"""Firecrawl 后端 — 云抓取兜底（自托管失败时的第三级）。"""
from __future__ import annotations

import httpx
from django.conf import settings

from myapp.services.collectors.base import BaseBackend, CollectedItem
from myapp.services.collectors.hotlist_parsers import get_hotlist_parser


class FirecrawlBackend(BaseBackend):
    name = 'firecrawl'

    def fetch(self, source, timeout: int = 30) -> list[CollectedItem]:
        url = (source.params or {}).get('url', '')
        if not url or not settings.FIRECRAWL_API_KEY:
            return []
        try:
            r = httpx.post(
                f'{settings.FIRECRAWL_API_URL.rstrip("/")}/v1/scrape',
                headers={'Authorization': f'Bearer {settings.FIRECRAWL_API_KEY}'},
                json={'url': url, 'formats': ['markdown']},
                timeout=timeout,
            )
            if r.status_code != 200:
                return []
            markdown = (r.json().get('data') or {}).get('markdown', '')
        except httpx.HTTPError:
            return []
        if not markdown:
            return []
        parser = get_hotlist_parser(source.slug)
        if parser is None:
            return []
        return parser(markdown)
```

`settings.py` 追加：

```python
    # Firecrawl 云抓取（兜底）
    FIRECRAWL_API_KEY=(str, ''),
    FIRECRAWL_API_URL=(str, 'https://api.firecrawl.dev'),
```

模块级：`FIRECRAWL_API_KEY = env('FIRECRAWL_API_KEY')`、`FIRECRAWL_API_URL = env('FIRECRAWL_API_URL')`。

`.env.example` 追加：

```
# Firecrawl 云抓取（可选，兜底）
FIRECRAWL_API_KEY=
FIRECRAWL_API_URL=https://api.firecrawl.dev
```

`myapp/services/collectors/__init__.py` 注册：

```python
from myapp.services.collectors.firecrawl import FirecrawlBackend
BACKEND_REGISTRY['firecrawl'] = FirecrawlBackend
```

- [ ] **Step 4: 运行确认通过**

Run: `.venv\Scripts\python.exe manage.py test myapp.tests.test_collectors_firecrawl -v 2`
Expected: PASS（2 tests）

- [ ] **Step 5: 提交**

```bash
git add myapp/services/collectors/firecrawl.py myapp/services/collectors/__init__.py myapp/tests/test_collectors_firecrawl.py myproject/settings.py .env.example
git commit -m "feat(collect): add Firecrawl cloud fallback backend"
```

---

### Task 8: Agent-Reach 后端（多平台 CLI）

**Files:**
- Create: `myapp/services/collectors/agent_reach.py`
- Modify: `myapp/services/collectors/__init__.py`（注册 `agent_reach`）
- Test: `myapp/tests/test_collectors_agent_reach.py`

**Interfaces:**
- Consumes: `settings.AGENT_REACH_CLI`、`CollectedItem`、`parse_liked_count`（Task 1）。
- Produces: `class AgentReachBackend(BaseBackend)`，`name='agent_reach'`，读 `source.params['platform']`（如 `bilibili`/`youtube`），subprocess 调 `agent-reach` 读取平台热榜并归一化。
- settings 新增：`AGENT_REACH_CLI`（默认 `''`，安装后填 `agent-reach` 可执行文件或脚本路径）。

> 归一化约定（对齐 Agent-Reach 返回字段）：标题 `title`；链接 `url`；互动量 `likes`/`views`/`comments` 取最大 → `heat_score`；描述 → `content`。数据质量不稳定源走本后端时由限速 + 验证阶段把关。

- [ ] **Step 1: 写失败测试**

`myapp/tests/test_collectors_agent_reach.py`：

```python
"""Agent-Reach 后端测试（mock 子进程）"""
from unittest.mock import patch
from django.test import TestCase, override_settings
from myapp.models import Platform, Source
from myapp.services.collectors.agent_reach import parse_agent_reach_output, AgentReachBackend

OUT = """## B站热门
1. 【测试】用AI做视频  B站UP
   - URL: https://www.bilibili.com/video/BV1
   - 播放: 2.3万  点赞: 4567  评论: 89
2. 测试第二   UP2
   - URL: https://www.bilibili.com/video/BV2
   - 播放: 1万   点赞: 123
"""


class ParseAgentReachOutputTest(TestCase):
    def test_normalize(self):
        items = parse_agent_reach_output(OUT)
        self.assertEqual(len(items), 2)
        self.assertEqual(items[0].title, '【测试】用AI做视频')
        self.assertEqual(items[0].heat_score, 23000)  # 播放 2.3万
        self.assertIn('bilibili.com', items[0].url)


class AgentReachBackendTest(TestCase):
    # hermetic：__file__ 必存在，使 Path(AGENT_REACH_CLI).is_file() 通过，subprocess 被 mock
    @override_settings(AGENT_REACH_CLI=__file__)
    def setUp(self):
        self.p = Platform.objects.create(name='B站', slug='bilibili', color='#111', icon='1')

    def test_fetch(self):
        source = Source.objects.create(
            name='B站热门', slug='bilibili-hot', source_type=Source.SourceType.AGENT_REACH,
            platform=self.p, params={'platform': 'bilibili'}, backend_chain=['agent_reach'],
        )
        fake = type('R', (), {'returncode': 0, 'stdout': OUT})
        with patch('myapp.services.collectors.agent_reach.subprocess.run',
                   return_value=fake()):
            items = AgentReachBackend().fetch(source)
        self.assertEqual(len(items), 2)

    def test_no_cli_returns_empty(self):
        source = Source.objects.create(
            name='B站热门', slug='bilibili-hot', source_type=Source.SourceType.AGENT_REACH,
            platform=self.p, params={'platform': 'bilibili'}, backend_chain=['agent_reach'],
        )
        with override_settings(AGENT_REACH_CLI=''):
            self.assertEqual(AgentReachBackend().fetch(source), [])
```

- [ ] **Step 2: 运行确认失败**

Run: `.venv\Scripts\python.exe manage.py test myapp.tests.test_collectors_agent_reach -v 2`
Expected: FAIL（`ModuleNotFoundError`）

- [ ] **Step 3: 实现 + settings**

`myapp/services/collectors/agent_reach.py`：

```python
"""Agent-Reach 后端 — 多平台读取/搜索（B站/油管/RSS等）。

调用 `agent-reach` CLI（settings.AGENT_REACH_CLI）。归一化：互动量取最大
（播放/点赞/评论/转发）映射 heat_score。
"""
from __future__ import annotations

import re
import subprocess
from pathlib import Path

from django.conf import settings

from myapp.services.collectors.base import BaseBackend, CollectedItem, parse_liked_count


def parse_agent_reach_output(text: str) -> list[CollectedItem]:
    """解析 agent-reach 的 Markdown 输出 → CollectedItem 列表。"""
    items: list[CollectedItem] = []
    blocks = re.split(r'\n\d+\.\s+', text)
    for block in blocks:
        lines = block.strip().split('\n')
        first = lines[0].strip() if lines else ''
        if not first or first.startswith(('#', '##')):
            continue
        # 标题行可能为 `标题  UP名`（2+ 空格分隔）→ 只取标题，丢弃作者
        title = re.split(r'\s{2,}|\t', first)[0].strip()
        url = ''
        content_parts: list[str] = []
        heat = 0
        for line in lines[1:]:
            s = line.strip().lstrip('- ').strip()
            m = re.match(r'URL:\s*(.+)', s, re.IGNORECASE)
            if m:
                url = m.group(1).strip()
                continue
            for key in ('播放', '点赞', '评论', '转发', 'views', 'likes', 'comments'):
                if key in s:
                    val = re.sub(rf'.*{key}[:\s]*', '', s).strip()
                    h = parse_liked_count(val.split()[0] if val else '0')
                    heat = max(heat, h)
                    break
            content_parts.append(s)
        if title and url:
            items.append(CollectedItem(
                title=title[:200],
                url=url,
                heat_score=heat,
                content='；'.join(content_parts),
            ))
    return items


class AgentReachBackend(BaseBackend):
    name = 'agent_reach'

    def fetch(self, source, timeout: int = 60) -> list[CollectedItem]:
        cli = settings.AGENT_REACH_CLI
        platform = (source.params or {}).get('platform', '')
        if not cli or not platform:
            return []
        if not Path(cli).is_file():
            return []
        cmd = [cli, 'read', platform, '--max', '20']
        try:
            result = subprocess.run(
                cmd, capture_output=True, text=True, timeout=timeout,
                encoding='utf-8', errors='replace',
            )
        except (FileNotFoundError, subprocess.TimeoutExpired):
            return []
        if result.returncode != 0:
            return []
        return parse_agent_reach_output(result.stdout)
```

`settings.py` 追加：

```python
    # Agent-Reach CLI（多平台读取/搜索，安装后填可执行路径）
    AGENT_REACH_CLI=(str, ''),
```

模块级：`AGENT_REACH_CLI = env('AGENT_REACH_CLI')`。

`.env.example` 追加：

```
# Agent-Reach CLI（pip 安装后填 agent-reach 可执行文件路径）
AGENT_REACH_CLI=
```

`myapp/services/collectors/__init__.py` 注册：

```python
from myapp.services.collectors.agent_reach import AgentReachBackend
BACKEND_REGISTRY['agent_reach'] = AgentReachBackend
```

- [ ] **Step 4: 运行确认通过**

Run: `.venv\Scripts\python.exe manage.py test myapp.tests.test_collectors_agent_reach -v 2`
Expected: PASS（3 tests —— ParseAgentReachOutputTest 1 + AgentReachBackendTest 2）

- [ ] **Step 5: 提交**

```bash
git add myapp/services/collectors/agent_reach.py myapp/services/collectors/__init__.py myapp/tests/test_collectors_agent_reach.py myproject/settings.py .env.example
git commit -m "feat(collect): add Agent-Reach multi-platform backend"
```

---

### Task 9: save_items 扩展（content + first_seen_at + HeatSnapshot 记录）

**Files:**
- Modify: `myapp/services/ingest.py`（`save_items`）
- Modify: `myapp/tests/test_ingest.py`
- Test: `myapp/tests/test_ingest.py`（复用现有文件）

**Interfaces:**
- Consumes: `CollectedItem`（Task 1，替换 `ScrapedItem` 引用）、`HotArticle`/`HeatSnapshot`（Task 2）。
- Produces: `save_items(items: list[CollectedItem], platform) -> tuple[int, int]`，行为：
  - 新建文章时写 `first_seen_at = now`；已存在保留原值。
  - 写入 `summary = item.content`（原 `item.summary` 字段改为 `content`）。
  - 每轮对每篇（新建/更新）记录一条 `HeatSnapshot`（heat=当前值, captured_at=now），已存在同 (article, captured_at) 则跳过（幂等）。

- [ ] **Step 1: 更新失败测试**

在 `myapp/tests/test_ingest.py` 中把 `ScrapedItem` 替换为 `CollectedItem`，`summary=` 改为 `content=`，并追加：

```python
from myapp.models import HeatSnapshot

    def test_first_seen_and_heat_snapshot_recorded(self):
        created, _ = ingest.save_items(
            self._items([('https://x.com/snap', 100)]), self.p
        )
        self.assertEqual(created, 1)
        a = HotArticle.objects.get(source_url='https://x.com/snap')
        self.assertIsNotNone(a.first_seen_at)
        snap = HeatSnapshot.objects.filter(article=a).first()
        self.assertIsNotNone(snap)
        self.assertEqual(snap.heat, 100)

    def test_heat_snapshot_idempotent_same_round(self):
        ingest.save_items(self._items([('https://x.com/s1', 100)]), self.p)
        ingest.save_items(self._items([('https://x.com/s1', 100)]), self.p)
        a = HotArticle.objects.get(source_url='https://x.com/s1')
        # 两轮刷新 captured_at 不同 → 两条快照
        self.assertEqual(HeatSnapshot.objects.filter(article=a).count(), 2)

    def test_content_maps_to_summary(self):
        ingest.save_items(
            [CollectedItem(title='标题', url='https://x.com/c', content='正文内容')],
            self.p,
        )
        a = HotArticle.objects.get(source_url='https://x.com/c')
        self.assertEqual(a.summary, '正文内容')
```

`test_ingest.py` 现有 `_items` 辅助改为：

```python
    def _items(self, urls_scores, **kw):
        return [
            CollectedItem(title=f'热点{i}', url=u, heat_score=s, **kw)
            for i, (u, s) in enumerate(urls_scores)
        ]
```

并把文件顶部 `from myapp.services.scrapers.base import ScrapedItem` 改为 `from myapp.services.collectors.base import CollectedItem`。

- [ ] **Step 2: 运行确认失败**

Run: `.venv\Scripts\python.exe manage.py test myapp.tests.test_ingest -v 2`
Expected: FAIL（`ImportError` 或 `first_seen_at`/`HeatSnapshot` 未实现）

- [ ] **Step 3: 实现 save_items**

`myapp/services/ingest.py` 中替换 `save_items`：

```python
from django.utils import timezone
from myapp.models import HeatSnapshot, HotArticle, Platform
from myapp.services.collectors.base import CollectedItem


def save_items(items: list[CollectedItem], platform: Platform) -> tuple[int, int]:
    """入库：按 source_url upsert + 下榜删除；记录 first_seen_at 与热度快照。

    - 新建文章写 first_seen_at；已存在保留。
    - item.content 写入 HotArticle.summary。
    - 每轮对每篇记录一条 HeatSnapshot（幂等：同 (article, captured_at) 跳过）。
    """
    if not items:
        return (0, 0)

    now = timezone.now()
    seen_urls: set[str] = set()
    created = updated = 0
    snap_rows: list[HeatSnapshot] = []

    for item in items:
        url = item.url
        if not url or url in seen_urls:
            continue
        seen_urls.add(url)
        defaults = {
            'title': item.title[:200],
            'summary': item.content,
            'heat_score': item.heat_score,
            'hot_level': item.hot_level,
            'published_at': item.published_at or now,
        }
        obj, was_created = HotArticle.objects.update_or_create(
            platform=platform, source_url=url, defaults=defaults,
        )
        if was_created:
            obj.first_seen_at = now
            obj.save(update_fields=['first_seen_at'])
            created += 1
        else:
            updated += 1
        snap_rows.append(HeatSnapshot(article=obj, heat=item.heat_score, captured_at=now))

    # 批量写快照（幂等：uniq_article_captured_at + ignore_conflicts）
    HeatSnapshot.objects.bulk_create(snap_rows, ignore_conflicts=True)

    HotArticle.objects.filter(platform=platform).exclude(source_url__in=seen_urls).delete()
    return created, updated
```

> 实现说明：`update_or_create` 返回 `(obj, was_created)`，直接复用 `obj.pk` 构造快照，避免二次查询；`ignore_conflicts=True` 依赖 `uniq_article_captured_at` 约束（Task 2）保证幂等（同一轮 `captured_at=now` 相同 → 冲突行被跳过）。

- [ ] **Step 4: 运行确认通过**

Run: `.venv\Scripts\python.exe manage.py test myapp.tests.test_ingest -v 2`
Expected: PASS（原 6 tests + 新增 3 tests）

- [ ] **Step 5: 提交**

```bash
git add myapp/services/ingest.py myapp/tests/test_ingest.py
git commit -m "feat(ingest): save_items writes content/first_seen_at + HeatSnapshot"
```

---

### Task 10: 上升话题识别

**Files:**
- Modify: `myapp/services/ingest.py`
- Test: `myapp/tests/test_rising_topics.py`

**Interfaces:**
- Consumes: `HeatSnapshot`（Task 2）、`HotArticle.first_seen_at`。
- Produces: `detect_rising_topics(window_hours=6, min_growth_ratio=0.5, top_n=20) -> list[dict]`，返回按「上升分」降序的列表，每项 `{article, title, platform_slug, heat, growth_ratio, first_seen_at}`。
  - **新上榜**：`first_seen_at` 在窗口内 → 上升分加成。
  - **升温**：最近两条快照热度比 `>= min_growth_ratio` → 计入；`growth_ratio = (cur - prev) / prev`。

- [ ] **Step 1: 写失败测试**

`myapp/tests/test_rising_topics.py`：

```python
"""上升话题识别测试"""
from datetime import timedelta
from django.test import TestCase
from django.utils import timezone
from myapp.models import Platform, HotArticle, HeatSnapshot
from myapp.services.ingest import detect_rising_topics


class DetectRisingTopicsTest(TestCase):
    def setUp(self):
        self.p = Platform.objects.create(name='微博', slug='weibo', color='#111', icon='1')

    def test_rising_heat_and_new_on_board(self):
        now = timezone.now()
        rising = HotArticle.objects.create(
            title='上升话题', summary='s', source_url='https://x.com/r',
            platform=self.p, heat_score=300, published_at=now, first_seen_at=now - timedelta(hours=1),
        )
        HotArticle.objects.create(
            title='稳定话题', summary='s', source_url='https://x.com/f',
            platform=self.p, heat_score=500, published_at=now, first_seen_at=now - timedelta(days=3),
        )
        HeatSnapshot.objects.create(article=rising, heat=100, captured_at=now - timedelta(hours=2))
        HeatSnapshot.objects.create(article=rising, heat=300, captured_at=now - timedelta(hours=1))
        # 稳定话题快照无增长
        HeatSnapshot.objects.create(article=HotArticle.objects.get(source_url='https://x.com/f'),
                                    heat=500, captured_at=now - timedelta(hours=2))
        HeatSnapshot.objects.create(article=HotArticle.objects.get(source_url='https://x.com/f'),
                                    heat=500, captured_at=now - timedelta(hours=1))

        result = detect_rising_topics()
        slugs = [r['title'] for r in result]
        self.assertIn('上升话题', slugs)
        self.assertNotIn('稳定话题', slugs)

    def test_growth_ratio_threshold(self):
        now = timezone.now()
        a = HotArticle.objects.create(
            title='微升', summary='s', source_url='https://x.com/m',
            platform=self.p, heat_score=120, published_at=now, first_seen_at=now - timedelta(days=1),
        )
        HeatSnapshot.objects.create(article=a, heat=100, captured_at=now - timedelta(hours=2))
        HeatSnapshot.objects.create(article=a, heat=120, captured_at=now - timedelta(hours=1))
        # 增长 0.2 < 0.5 阈值 → 不计入
        self.assertEqual(detect_rising_topics(), [])
```

- [ ] **Step 2: 运行确认失败**

Run: `.venv\Scripts\python.exe manage.py test myapp.tests.test_rising_topics -v 2`
Expected: FAIL（`cannot import name 'detect_rising_topics'`）

- [ ] **Step 3: 实现**

`myapp/services/ingest.py` 追加：

```python
def detect_rising_topics(
    window_hours: int = 6,
    min_growth_ratio: float = 0.5,
    top_n: int = 20,
) -> list[dict]:
    """识别上升话题：新上榜（first_seen 在窗口内）或最近快照显著升温。

    返回按上升分降序的列表，每项含 article/title/platform_slug/heat/growth_ratio。
    """
    now = timezone.now()
    cutoff = now - timedelta(hours=window_hours)
    scored: list[dict] = []

    # 新上榜（窗口内首次出现）—— 直接计入
    new_articles = HotArticle.objects.filter(first_seen_at__gte=cutoff).select_related('platform')
    for a in new_articles:
        scored.append({
            'article': a, 'title': a.title, 'platform_slug': a.platform.slug,
            'heat': a.heat_score, 'growth_ratio': None, 'first_seen_at': a.first_seen_at,
            'score': 2.0,
        })

    # 升温（最近两条快照显著增长）—— 且不是新上榜重复
    existing_ids = {d['article'].pk for d in scored}
    for a in HotArticle.objects.exclude(pk__in=existing_ids).prefetch_related('heat_snapshots'):
        snaps = list(a.heat_snapshots.order_by('-captured_at')[:2])
        if len(snaps) < 2:
            continue
        prev, cur = snaps[1].heat, snaps[0].heat
        if prev <= 0:
            continue
        ratio = (cur - prev) / prev
        if ratio >= min_growth_ratio:
            scored.append({
                'article': a, 'title': a.title, 'platform_slug': a.platform.slug,
                'heat': cur, 'growth_ratio': ratio, 'first_seen_at': a.first_seen_at,
                'score': ratio,
            })

    scored.sort(key=lambda d: d['score'], reverse=True)
    return scored[:top_n]
```

`ingest.py` 顶部补 import：`from datetime import timedelta`（若未导入）。

- [ ] **Step 4: 运行确认通过**

Run: `.venv\Scripts\python.exe manage.py test myapp.tests.test_rising_topics -v 2`
Expected: PASS（2 tests）

- [ ] **Step 5: 提交**

```bash
git add myapp/services/ingest.py myapp/tests/test_rising_topics.py
git commit -m "feat(ingest): add rising topic detection (new on board + heat growth)"
```

---

### Task 11: fetch_all 改为源驱动 + 删除旧抓取器 + 命令/种子更新

**Files:**
- Modify: `myapp/services/ingest.py`（`fetch_all`；**保留 `_active_platforms`** —— `analyze_all` / `_generate_llm_trends` 仍按 Platform 分析）
- Delete: `myapp/services/scrapers/`（整个包：base.py + 6 平台模块 + `__init__.py`）
- Create: `myapp/management/commands/seed_sources.py`
- Modify: `myapp/management/commands/seed_platforms.py`
- Modify: `myapp/management/commands/fetch_hot.py`
- Modify: `myapp/views.py`（可选：`fetch_all` 统计结构不变即可）
- Modify: `myapp/tests/test_scrapers.py`（替换为 `test_collectors` 已覆盖 → **删除**）
- Test: `myapp/tests/test_fetch_sources.py`（新）

**Interfaces:**
- Consumes: `Source`（Task 2）、`run_source`（Task 3）、`save_items`（Task 9）。
- Produces:
  - `fetch_all(source_slug: str | None = None) -> dict`（结构不变：`platforms/created/updated/failed/skipped`；内部改为并发跑 `Source`）。
  - `_collect_source(source) -> list[CollectedItem]`（`run_source` 包装）。
  - `seed_sources` 管理命令：默认源集（见下）。
  - `seed_platforms` 更新为新平台集：微博/百度/头条/知乎/B站/油管/RSS。
  - `fetch_hot --source <slug>`（原 `--platform` 改为 `--source`）。

- [ ] **Step 1: 写失败测试**

`myapp/tests/test_fetch_sources.py`：

```python
"""源驱动采集编排测试"""
from unittest.mock import patch
from django.test import TestCase
from myapp.models import Platform, Source
from myapp.services import ingest
from myapp.services.collectors.base import CollectedItem


class FetchSourcesTest(TestCase):
    def setUp(self):
        self.p = Platform.objects.create(name='微博', slug='weibo', color='#111', icon='1')

    def test_fetch_all_runs_sources(self):
        Source.objects.create(
            name='微博热搜', slug='weibo-hot', source_type=Source.SourceType.HOTLIST_PAGE,
            platform=self.p, backend_chain=['_probe'],
        )
        with patch('myapp.services.ingest._collect_source',
                   return_value=[CollectedItem(title='话题', url='https://x.com/1', heat_score=100)]) as m:
            result = ingest.fetch_all()
        self.assertEqual(result['created'], 1)
        m.assert_called_once()
        self.assertEqual(Source.objects.get(slug='weibo-hot').last_collected_at is not None, True)

    def test_failed_source_isolated(self):
        Source.objects.create(
            name='坏源', slug='bad', source_type=Source.SourceType.HOTLIST_PAGE,
            platform=self.p, backend_chain=['_probe'],
        )
        with patch('myapp.services.ingest._collect_source', side_effect=RuntimeError('down')):
            result = ingest.fetch_all()
        self.assertIn('bad', result['failed'])
        self.assertEqual(result['created'], 0)
```

- [ ] **Step 2: 运行确认失败**

Run: `.venv\Scripts\python.exe manage.py test myapp.tests.test_fetch_sources -v 2`
Expected: FAIL（`fetch_all` 仍是平台版，报 `_collect_source` 不存在）

- [ ] **Step 3: 实现**

`ingest.py` 中替换 `fetch_all` 并新增 `_collect_source`（`_active_platforms` 保留不动，仍供 `analyze_all` 使用）：

```python
from concurrent.futures import ThreadPoolExecutor, as_completed
from myapp.models import HotArticle, Platform, Source
from myapp.services.collectors import run_source
from myapp.services.collectors.base import CollectedItem


def _collect_source(source: Source) -> list[CollectedItem]:
    """跑单个源的后端链，返回归一化条目（后端内部已限速/重试）。"""
    items, _err = run_source(source)
    return items


def fetch_all(source_slug: str | None = None) -> dict:
    """并发采集所有启用源，返回统计结果 dict（结构不变）。"""
    sources = list(Source.objects.filter(is_active=True))
    if source_slug:
        sources = [s for s in sources if s.slug == source_slug]

    result: dict = {'platforms': len(sources), 'created': 0, 'updated': 0,
                    'failed': [], 'skipped': []}
    if not sources:
        return result

    now = timezone.now()
    with ThreadPoolExecutor(max_workers=min(len(sources), 8)) as executor:
        future_map = {executor.submit(_collect_source, s): s for s in sources}
        for future in as_completed(future_map):
            source = future_map[future]
            try:
                items = future.result()
            except Exception as e:  # noqa: BLE001
                result['failed'].append(source.slug)
                source.last_collected_at = now
                source.last_result = {'status': 'error', 'message': str(e)}
                source.save(update_fields=['last_collected_at', 'last_result'])
                continue
            if not items:
                result['skipped'].append(source.slug)
                source.last_collected_at = now
                source.last_result = {'status': 'empty'}
                source.save(update_fields=['last_collected_at', 'last_result'])
                continue
            created, updated = save_items(items, source.platform)
            result['created'] += created
            result['updated'] += updated
            source.last_collected_at = now
            source.last_result = {
                'status': 'ok',
                'created': created, 'updated': updated, 'count': len(items),
            }
            source.save(update_fields=['last_collected_at', 'last_result'])
    return result
```

删除 `myapp/services/scrapers/` 整个目录。`ingest.py` 移除 `from myapp.services.scrapers import ...` 与 `from myapp.services.scrapers.base import ScrapedItem` 旧引用（Task 9 已换成 collectors）。

删除 `myapp/tests/test_scrapers.py`（解析逻辑已迁移至 collectors 各测试）。

`myapp/management/commands/seed_sources.py`：

```python
"""初始化默认数据源（幂等，可重复执行）。"""
from django.core.management.base import BaseCommand

from myapp.models import Platform, Source

SOURCES = [
    # 热榜页（Crawl4AI 主 → Firecrawl 兜底）
    {'slug': 'weibo-hot', 'name': '微博热搜', 'type': Source.SourceType.HOTLIST_PAGE,
     'platform': 'weibo', 'params': {'url': 'https://s.weibo.com/top/summary'},
     'chain': ['crawl4ai', 'firecrawl'], 'order': 1},
    {'slug': 'baidu-hot', 'name': '百度热搜', 'type': Source.SourceType.HOTLIST_PAGE,
     'platform': 'baidu', 'params': {'url': 'https://top.baidu.com/board?tab=realtime'},
     'chain': ['crawl4ai', 'firecrawl'], 'order': 2},
    {'slug': 'toutiao-hot', 'name': '头条热榜', 'type': Source.SourceType.HOTLIST_PAGE,
     'platform': 'toutiao', 'params': {'url': 'https://www.toutiao.com/trending/'},
     'chain': ['crawl4ai', 'firecrawl'], 'order': 3},
    {'slug': 'zhihu-hot', 'name': '知乎热榜', 'type': Source.SourceType.HOTLIST_PAGE,
     'platform': 'zhihu', 'params': {'url': 'https://www.zhihu.com/hot'},
     'chain': ['crawl4ai', 'firecrawl'], 'order': 4},
    # Agent-Reach 扩平台
    {'slug': 'bilibili-hot', 'name': 'B站热门', 'type': Source.SourceType.AGENT_REACH,
     'platform': 'bilibili', 'params': {'platform': 'bilibili'},
     'chain': ['agent_reach'], 'order': 5},
    {'slug': 'youtube-hot', 'name': '油管热门', 'type': Source.SourceType.AGENT_REACH,
     'platform': 'youtube', 'params': {'platform': 'youtube'},
     'chain': ['agent_reach'], 'order': 6},
    # AnySearch 关键词兜底
    {'slug': 'keyword-fallback', 'name': '关键词兜底', 'type': Source.SourceType.KEYWORD_SEARCH,
     'platform': 'fallback', 'params': {'query': '今日热点'},
     'chain': ['anysearch'], 'order': 7},
]


class Command(BaseCommand):
    help = '初始化默认数据源（幂等，可重复执行；依赖 seed_platforms 先建平台）'

    def handle(self, *args, **options):
        created = updated = 0
        for data in SOURCES:
            platform = Platform.objects.filter(slug=data['platform']).first()
            if platform is None:
                self.stdout.write(self.style.WARNING(f'平台 {data["platform"]} 不存在，跳过 {data["slug"]}'))
                continue
            defaults = {
                'name': data['name'],
                'source_type': data['type'],
                'platform': platform,
                'params': data['params'],
                'backend_chain': data['chain'],
                'sort_order': data['order'],
            }
            _, was_created = Source.objects.update_or_create(slug=data['slug'], defaults=defaults)
            created += was_created
            updated += (not was_created)
        self.stdout.write(self.style.SUCCESS(f'源初始化完成: 新建 {created}, 更新 {updated}'))
```

`seed_platforms.py` 更新 `PLATFORMS`：

```python
PLATFORMS = [
    {'name': '微博', 'slug': 'weibo', 'color': '#e6162d', 'icon': '💬', 'display_type': 'ranked', 'sort_order': 1},
    {'name': '百度', 'slug': 'baidu', 'color': '#2932e1', 'icon': '🔎', 'display_type': 'ranked', 'sort_order': 2},
    {'name': '头条', 'slug': 'toutiao', 'color': '#e5433b', 'icon': '📰', 'display_type': 'ranked', 'sort_order': 3},
    {'name': '知乎', 'slug': 'zhihu', 'color': '#0084ff', 'icon': '🧠', 'display_type': 'ranked', 'sort_order': 4},
    {'name': 'B站', 'slug': 'bilibili', 'color': '#fb7299', 'icon': '📺', 'display_type': 'feed', 'sort_order': 5},
    {'name': '油管', 'slug': 'youtube', 'color': '#ff7b72', 'icon': '▶️', 'display_type': 'feed', 'sort_order': 6},
    {'name': 'RSS', 'slug': 'rss', 'color': '#ff6600', 'icon': '📡', 'display_type': 'feed', 'sort_order': 7},
    {'name': '兜底', 'slug': 'fallback', 'color': '#64748b', 'icon': '🧩', 'display_type': 'feed', 'sort_order': 8},
]
```

> 注：旧平台（抖音/小红书/央视）在既有库中仍存在，本命令不删除；如需停用可在验证阶段手动 `is_active=False`。

`fetch_hot.py` 参数改 `--source`，文案同步：

```python
    def add_arguments(self, parser):
        parser.add_argument('--source', type=str, default=None, help='指定源 slug（不指定则采集全部）')

    def handle(self, *args, **options):
        result = ingest.fetch_all(options['source'])
        ...  # 其余输出逻辑不变
```

- [ ] **Step 4: 运行确认通过**

Run: `.venv\Scripts\python.exe manage.py test myapp.tests.test_fetch_sources -v 2`
再跑全量：`.venv\Scripts\python.exe manage.py test myapp.tests -v 2`
Expected: PASS（删除 test_scrapers 后全量通过）

- [ ] **Step 5: 提交**

```bash
git add -A
git rm -r myapp/services/scrapers myapp/tests/test_scrapers.py
git commit -m "feat(ingest): source-driven fetch_all, delete hand-written scrapers, add seed_sources"
```

---

### Task 12: 采集状态 API + 设置汇总

**Files:**
- Modify: `myapp/views.py`
- Modify: `myapp/urls.py`
- Modify: `myapp/serializers.py`
- Modify: `myproject/settings.py`
- Modify: `.env.example`
- Test: `myapp/tests/test_api.py`

**Interfaces:**
- Consumes: `Source`（Task 2）、`detect_rising_topics`（Task 10）。
- Produces:
  - `GET /api/collection-status/` → `{sources: [...], rising_topics: [...]}`（源健康 + 上升话题，供 P3 采集状态页）。
  - settings 新增采集限速：`COLLECT_MIN_INTERVAL_SECONDS`（默认 2.0）、`COLLECT_MAX_WORKERS`（默认 8）。
  - `.env.example` 补充上述两项 + 四个后端配置汇总。

- [ ] **Step 1: 写失败测试**

在 `myapp/tests/test_api.py` 追加：

```python
from myapp.models import Source

class CollectionStatusTest(TestCase):
    def setUp(self):
        self.client.force_authenticate(user=None)  # AllowAny 视图，无需登录
        from django.contrib.auth.models import User
        self.user = User.objects.create_user(username='t', password='p')
        self.client.force_authenticate(user=self.user)
        self.p = Platform.objects.create(name='微博', slug='weibo', color='#111', icon='1')

    def test_collection_status_lists_sources(self):
        Source.objects.create(
            name='微博热搜', slug='weibo-hot', source_type=Source.SourceType.HOTLIST_PAGE,
            platform=self.p, backend_chain=['crawl4ai', 'firecrawl'],
            last_result={'status': 'ok', 'count': 10},
        )
        resp = self.client.get('/api/collection-status/')
        self.assertEqual(resp.status_code, 200)
        data = resp.json()
        self.assertEqual(len(data['sources']), 1)
        self.assertEqual(data['sources'][0]['slug'], 'weibo-hot')
        self.assertIn('rising_topics', data)
```

> 注：`/api/collection-status/` 权限与现有 `refresh/` 一致（`@api_view(['GET'])` + `permissions.IsAuthenticated`）。

- [ ] **Step 2: 运行确认失败**

Run: `.venv\Scripts\python.exe manage.py test myapp.tests.test_api -v 2`
Expected: FAIL（404 / `collection-status` 无路由）

- [ ] **Step 3: 实现**

`myapp/serializers.py` 追加：

```python
from myapp.models import Source

class SourceStatusSerializer(serializers.ModelSerializer):
    platform = serializers.CharField(source='platform.slug', read_only=True)

    class Meta:
        model = Source
        fields = ['slug', 'name', 'source_type', 'platform', 'backend_chain',
                  'is_active', 'last_collected_at', 'last_result']
```

`myapp/views.py` 追加：

```python
from myapp.models import Platform, HotArticle, Source
from myapp.serializers import SourceStatusSerializer

@api_view(['GET'])
def collection_status(request):
    """采集状态聚合：源健康 + 上升话题（P3 采集状态页数据源）"""
    sources = Source.objects.select_related('platform').filter(is_active=True).order_by('sort_order')
    rising = ingest.detect_rising_topics(top_n=10)
    return Response({
        'sources': SourceStatusSerializer(sources, many=True).data,
        'rising_topics': [
            {'title': r['title'], 'platform': r['platform_slug'],
             'heat': r['heat'], 'growth_ratio': r['growth_ratio'],
             'first_seen_at': r['first_seen_at']}
            for r in rising
        ],
    })
```

`myapp/urls.py` 追加 import 与路由：

```python
from myapp.views import collection_status

urlpatterns = [
    ...,
    path('collection-status/', collection_status, name='collection-status'),
]
```

`settings.py` 追加采集限速（AnySearch 配置附近）：

```python
    # 采集限速（每后端最小间隔秒 + 最大并发源数）
    COLLECT_MIN_INTERVAL_SECONDS=(float, 2.0),
    COLLECT_MAX_WORKERS=(int, 8),
```

模块级：`COLLECT_MIN_INTERVAL_SECONDS = env('COLLECT_MIN_INTERVAL_SECONDS')`、`COLLECT_MAX_WORKERS = env('COLLECT_MAX_WORKERS')`。

> 注：`RateLimiter`（Task 1）默认 `min_interval=2.0`；如要从 settings 传入，后端构造时读 `settings.COLLECT_MIN_INTERVAL_SECONDS`（本计划各后端构造为无参 `BaseBackend()`，限速以默认值生效，后续可在验证阶段接入配置）。

`.env.example` 补充采集段：

```
# ---- 采集 ----
# Agent-Reach CLI（pip 安装后填可执行路径）
AGENT_REACH_CLI=
# Crawl4AI 自托管渲染服务（可选，空则直连抓 HTML）
CRAWL4AI_URL=
# Firecrawl 云抓取（可选，兜底）
FIRECRAWL_API_KEY=
FIRECRAWL_API_URL=https://api.firecrawl.dev
# 每后端最小间隔（秒）+ 最大并发源数
COLLECT_MIN_INTERVAL_SECONDS=2.0
COLLECT_MAX_WORKERS=8
```

- [ ] **Step 4: 运行确认通过**

Run: `.venv\Scripts\python.exe manage.py test myapp.tests.test_api -v 2`
再跑全量：`.venv\Scripts\python.exe manage.py test myapp.tests -v 2`
Expected: PASS

- [ ] **Step 5: 提交**

```bash
git add myapp/views.py myapp/urls.py myapp/serializers.py myproject/settings.py .env.example myapp/tests/test_api.py
git commit -m "feat(api): add collection status endpoint + rising topics + collect rate settings"
```

---

## 验证清单（P1 完成时）

1. 全量测试通过：`.venv\Scripts\python.exe manage.py test myapp.tests -v 2`（旧抓取器测试已删，collectors/ingest/api 全绿）。
2. 初始化：`migrate` → `seed_platforms` → `seed_sources`。
3. 手动采集：`.venv\Scripts\python.exe -X utf8 manage.py fetch_hot`，观察 `last_result` 各源状态；再跑一次验证 upsert 与 `HeatSnapshot` 累计。
4. API 冒烟：`GET /api/collection-status/` 返回源列表与上升话题。
5. **数据质量门槛**（达标后才引入周期任务，规格 §10）：热榜页源连续 5 轮解析成功率 ≥ 90%、热度字段填充率 ≥ 90%、无「频繁访问/被封」记录。

## 自审记录

- **规格覆盖**：Source 模型（T2）· 四后端（T4-T8）· 路由回退/错误隔离（T3）· 归一化 CollectedItem（T1）· 热榜解析器（T5）· 趋势轨迹 first_seen_at + HeatSnapshot（T2/T9）· 上升话题（T10）· 源驱动 fetch_all（T11）· seed 命令（T11）· 采集状态端点（T12）· 限速/重试（T1/T3）· 手动刷新保留（T11）· 旧抓取器删除（T11）。无缺口。
- **无占位符**：所有步骤含真实代码与测试。
- **类型一致性**：`CollectedItem` 全计划统一；`run_source -> tuple[list, str|None]`（T3 定义，T11 使用，`_collect_source` 丢弃 error）；`save_items(items, platform)` 签名不变（T9）；`detect_rising_topics()` 返回 dict 列表（T10 定义，T12 消费字段名一致）；`_active_platforms` 保留（T11 仅改 `fetch_all`，`analyze_all` 仍按 Platform 分析，故不删除）。
