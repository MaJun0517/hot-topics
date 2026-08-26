# 热点资讯 · 前端资讯平台重构 Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 将「每日热点」前端重构为资讯平台「热点资讯」——扩大内容区、新增 ECharts Bento 数据看板与动画、详情页改双栏，并补 3 处后端能力（og:image / related / heat-history）。

**Architecture:** 后端先行（独立可测：CollectedItem 增加 cover_image + og:image 尽力抓取、ArticleViewSet 增加 related action、新增 heat-history 视图）；前端按 基础（依赖/令牌/图表/动画）→ Shell/首页 → 详情/平台 → 收尾 顺序推进。前端零新重框架，仅新增 `echarts-wordcloud` + `lucide-vue-next`（echarts ^6.1.0 已在依赖）。看板用 ECharts 按需引入，动画纯 CSS/Vue Transition/ECharts 内置（不引 GSAP）。

**Tech Stack:** Django 6 + DRF + PostgreSQL 18（后端）；Vue 3 + Vite 8 + Pinia + vue-router（前端）；echarts + echarts-wordcloud + lucide-vue-next。

## Global Constraints

- 端口不变：前端 **5175**、后端 8000；测试命令 `.venv\Scripts\python.exe -X utf8 manage.py test myapp.tests`
- 品牌改名：**热点资讯**（替换 UI 中的「每日热点/热点浏览/热点总览」文案；`TITLES` map 同步）
- 设计令牌一律走 `frontend/src/assets/styles/variables.css`，深色模式用 `html[data-theme=dark]` 覆盖；新增琥珀强调 `--color-heat`（light `#d97706` / dark `#fbbf24`）
- 平台 glyph（微博💬/百度🔎等 emoji）是 DB 品牌标记，**保留**；导航/系统图标改用 **lucide-vue-next** SVG
- 后端**无新迁移**（`HotArticle.cover_image` 字段已存在，序列化已暴露）；HeatSnapshot 按日聚合用 PostgreSQL `to_char(captured_at AT TIME ZONE 'Asia/Shanghai', 'YYYY-MM-DD')`（对齐 `ai_usage_summary` 既有写法）
- og:image 抓取：用 `httpx`（采集后端既有依赖），仅**新建文章**且无内嵌图时抓取，`timeout=2.5`，任何失败返回 None 不阻塞该条
- 采集 `save_items` upsert 语义：`defaults` **只在有图时才写 cover_image**，避免 update 清空已存图
- ECharts 统一经 `charts/BaseChart.vue`（核心注册 Line/Bar/Pie + Grid/Tooltip/Legend/Title + CanvasRenderer）；词云单独组件自注册 `echarts-wordcloud`
- 动画零新依赖：CSS 过渡 150-300ms、Vue `<transition>` 路由切换、ECharts `animationDuration: 400`、`prefers-reduced-motion` 关闭动画
- 前端构建校验：`cd frontend && npm run build`；服务校验：`npm run dev -- --host 0.0.0.0 --port 5175`（后端 `manage.py runserver 0.0.0.0:8000`）
- 提交规范：每个 Task 末尾一个独立 commit，`feat:`/`refactor:`/`style:` 前缀 + 中文说明

---

## 阶段 A：后端（独立可测）

### Task 1: 采集填充 cover_image（og:image 尽力抓取）

**Files:**
- Modify: `myapp/services/collectors/base.py`（`CollectedItem` 加字段 + `fetch_og_image` 工具）
- Modify: `myapp/services/ingest.py`（`save_items` 写入 cover_image）
- Test: `myapp/tests/test_ingest.py`（追加用例）

**Interfaces:**
- Consumes: 现有 `CollectedItem` dataclass（`title/url/heat_score/content/hot_level/published_at`）
- Produces: `CollectedItem.cover_image: str | None`；`fetch_og_image(url: str, timeout: float = 2.5) -> str | None`；`save_items` 新建文章时写入 cover_image

- [ ] **Step 1: 写失败测试**（追加到 `myapp/tests/test_ingest.py` 末尾）

```python
from myapp.services.collectors.base import CollectedItem, fetch_og_image


class OgImageTests(TestCase):
    def setUp(self):
        self.plat = Platform.objects.create(
            name='测试', slug='testplat', category='hot', color='#000000',
            icon='T', display_type='ranked', sort_order=1, is_active=True,
        )

    def test_save_items_persists_item_cover_image(self):
        item = CollectedItem(title='x', url='http://a.example/1',
                             heat_score=1, content='c', cover_image='http://a.example/img.jpg')
        save_items([item], self.plat)
        art = HotArticle.objects.get(source_url='http://a.example/1')
        self.assertEqual(art.cover_image, 'http://a.example/img.jpg')

    def test_fetch_og_image_returns_none_on_failure(self):
        self.assertIsNone(fetch_og_image('http://127.0.0.1:9/nope'))
```

- [ ] **Step 2: 跑测试确认失败**

Run: `.venv\Scripts\python.exe -X utf8 manage.py test myapp.tests.test_ingest.OgImageTests -v 2`
Expected: FAIL —— `fetch_og_image` 不存在 / `CollectedItem` 无 `cover_image` 参数

- [ ] **Step 3: 实现 base.py**（`import re`、`import httpx` 追加到文件头）

```python
import httpx  # 采集后端既有 HTTP 客户端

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
```

并在 `CollectedItem` dataclass 追加字段：

```python
@dataclass
class CollectedItem:
    title: str
    url: str
    heat_score: int = 0
    content: str = ''
    hot_level: int = 0
    published_at: datetime | None = None
    cover_image: str | None = None
```

- [ ] **Step 4: 实现 ingest.py 的 save_items**

```python
from myapp.services.collectors.base import CollectedItem, fetch_og_image

        defaults = {
            'title': item.title[:200],
            'summary': item.content,
            'heat_score': item.heat_score,
            'hot_level': item.hot_level,
            'published_at': item.published_at or now,
        }
        if item.cover_image:
            defaults['cover_image'] = item.cover_image
        obj, was_created = HotArticle.objects.update_or_create(
            platform=platform, source_url=url, defaults=defaults,
        )
        if was_created:
            obj.first_seen_at = now
            fields = ['first_seen_at']
            if not obj.cover_image:
                img = fetch_og_image(url)   # 仅新建文章尽力抓取，失败返回 None
                if img:
                    obj.cover_image = img
                    fields.append('cover_image')
            obj.save(update_fields=fields)
            created += 1
        else:
            updated += 1
```

- [ ] **Step 5: 跑测试确认通过**

Run: `.venv\Scripts\python.exe -X utf8 manage.py test myapp.tests.test_ingest -v 1`
Expected: PASS（OgImageTests 两个用例 + 既有 ingest 用例全绿）

- [ ] **Step 6: 跑全量测试**

Run: `.venv\Scripts\python.exe -X utf8 manage.py test myapp.tests`
Expected: 全部通过

- [ ] **Step 7: 提交**

```bash
git add myapp/services/collectors/base.py myapp/services/ingest.py myapp/tests/test_ingest.py
git commit -m "feat(collector): 采集填充 cover_image — CollectedItem 加字段 + og:image 尽力抓取(仅新建文章,失败不阻塞)"
```

---

### Task 2: 文章相关推荐端点 `/api/articles/<id>/related/`

**Files:**
- Create: `myapp/services/related.py`
- Modify: `myapp/views.py`（`ArticleViewSet` 加 `related` action；`rest_framework.decorators` 增加 `action` 导入）
- Test: `myapp/tests/test_related.py`

**Interfaces:**
- Produces: `get_related_articles(article: HotArticle, top_n: int = 8) -> list[HotArticle]`；GET `articles/{id}/related/` → `{"results": [HotArticleListSerializer...]}`
- Consumes: `HotArticle`、`jieba`（已在依赖）

- [ ] **Step 1: 写失败测试**（新建 `myapp/tests/test_related.py`）

```python
from datetime import timedelta

from django.test import TestCase
from django.utils import timezone
from rest_framework.test import APIClient

from myapp.models import Platform, HotArticle


class RelatedEndpointTests(TestCase):
    def setUp(self):
        self.client = APIClient()
        now = timezone.now()
        self.p1 = Platform.objects.create(name='P1', slug='p1', category='hot',
                                          color='#111111', icon='P', display_type='ranked',
                                          sort_order=1, is_active=True)
        self.p2 = Platform.objects.create(name='P2', slug='p2', category='hot',
                                          color='#222222', icon='P', display_type='ranked',
                                          sort_order=2, is_active=True)
        self.base = HotArticle.objects.create(
            title='跨平台事件热度持续攀升', summary='s', source_url='http://a.example/1',
            platform=self.p1, heat_score=100, published_at=now, ai_keywords=['事件', '热搜'],
            created_at=now)
        self.rel = HotArticle.objects.create(
            title='跨平台事件官方最新回应', summary='s', source_url='http://a.example/2',
            platform=self.p1, heat_score=90, published_at=now, ai_keywords=['事件', '回应'],
            created_at=now)
        self.other = HotArticle.objects.create(
            title='某款芯片发布', summary='s', source_url='http://a.example/3',
            platform=self.p2, heat_score=50, published_at=now, ai_keywords=['芯片'],
            created_at=now)

    def test_related_excludes_self_and_orders_by_overlap(self):
        resp = self.client.get(f'/api/articles/{self.base.id}/related/')
        self.assertEqual(resp.status_code, 200)
        ids = [r['id'] for r in resp.data['results']]
        self.assertNotIn(self.base.id, ids)
        self.assertIn(self.rel.id, ids)
        self.assertNotIn(self.other.id, ids)
        self.assertEqual(ids[0], self.rel.id)

    def test_related_falls_back_to_same_platform_when_no_overlap(self):
        base = HotArticle.objects.create(
            title='冷门冷门独家', summary='s', source_url='http://a.example/4',
            platform=self.p2, heat_score=10, published_at=timezone.now(), ai_keywords=['独家'],
            created_at=timezone.now())
        resp = self.client.get(f'/api/articles/{base.id}/related/')
        self.assertEqual(resp.status_code, 200)
        ids = [r['id'] for r in resp.data['results']]
        self.assertNotIn(base.id, ids)
        self.assertTrue(all(
            HotArticle.objects.get(id=i).platform_id == base.platform_id for i in ids))
```

- [ ] **Step 2: 跑测试确认失败**

Run: `.venv\Scripts\python.exe -X utf8 manage.py test myapp.tests.test_related -v 2`
Expected: FAIL —— 404 或无 `related` action

- [ ] **Step 3: 新建 `myapp/services/related.py`**

```python
"""相关推荐：AI 关键词 + 标题分词交集，同平台/热度档加分。"""
from datetime import timedelta

import jieba
from django.utils import timezone

from myapp.models import HotArticle


def _tokens_of(a: HotArticle) -> set[str]:
    kw = set(a.ai_keywords or [])
    kw |= {t.strip() for t in jieba.cut(a.title) if t.strip()}
    return kw


def get_related_articles(article: HotArticle, top_n: int = 8) -> list[HotArticle]:
    """候选限最近 7 天，避免全表遍历；无交集时回落同平台最热。"""
    cutoff = timezone.now() - timedelta(days=7)
    candidates = (HotArticle.objects.select_related('platform')
                  .filter(created_at__gte=cutoff)
                  .exclude(pk=article.pk))

    seed = _tokens_of(article)
    scored: list[tuple[float, HotArticle]] = []
    for a in candidates.iterator(chunk_size=500):
        overlap = len(seed & _tokens_of(a))
        if overlap == 0:
            continue
        score = overlap * 10.0
        if a.platform_id == article.platform_id:
            score += 5.0
        score += max(0.0, 5.0 - abs(a.heat_score - article.heat_score) / 10000.0)
        scored.append((score, a))

    scored.sort(key=lambda x: x[0], reverse=True)
    if not scored:
        return list(HotArticle.objects.select_related('platform')
                    .filter(platform=article.platform)
                    .exclude(pk=article.pk)
                    .order_by('-heat_score')[:top_n])
    return [a for _, a in scored[:top_n]]
```

- [ ] **Step 4: 在 `myapp/views.py` 加 action**

把第 12 行 `from rest_framework.decorators import api_view, permission_classes` 改为 `from rest_framework.decorators import action, api_view, permission_classes`；在 `ArticleViewSet` 类内（`get_serializer_class` 之后）追加：

```python
    @action(detail=True, methods=['get'])
    def related(self, request, pk=None):
        """相关推荐：关键词交集 + 同平台 + 热度档（services/related.py）。"""
        from myapp.services.related import get_related_articles
        results = get_related_articles(self.get_object(), top_n=8)
        return Response({'results': HotArticleListSerializer(results, many=True).data})
```

> URL 由 router 自动生成：`articles/{pk}/related/`，无需改 urls.py。

- [ ] **Step 5: 跑测试确认通过**

Run: `.venv\Scripts\python.exe -X utf8 manage.py test myapp.tests.test_related myapp.tests.test_api -v 1`
Expected: PASS

- [ ] **Step 6: 提交**

```bash
git add myapp/services/related.py myapp/views.py myapp/tests/test_related.py
git commit -m "feat(api): 文章相关推荐端点 /api/articles/<id>/related/ — 关键词交集+同平台+热度档, 候选限7天, 无交集回落同平台"
```

---

### Task 3: 热度历史端点 `/api/heat-history/?days=7`

**Files:**
- Modify: `myapp/views.py`（`heat_history` 视图 + 导入 `HeatSnapshot`、`Count`）
- Modify: `myapp/urls.py`（注册 path）
- Test: `myapp/tests/test_heat_history.py`

**Interfaces:**
- Produces: GET `/api/heat-history/?days=7` → `{"days": int, "points": [{"date": "YYYY-MM-DD", "count": int, "total_heat": int, "platforms": {"slug": heat}}]}`
- Consumes: `HeatSnapshot`（`article FK` / `heat` / `captured_at`）

- [ ] **Step 1: 写失败测试**（新建 `myapp/tests/test_heat_history.py`）

```python
from datetime import timedelta

from django.test import TestCase
from django.utils import timezone
from rest_framework.test import APIClient

from myapp.models import Platform, HotArticle, HeatSnapshot


class HeatHistoryTests(TestCase):
    def setUp(self):
        self.client = APIClient()
        self.p = Platform.objects.create(name='T', slug='t', category='hot',
                                         color='#000000', icon='T', display_type='ranked',
                                         sort_order=1, is_active=True)
        self.a = HotArticle.objects.create(title='x', summary='s', source_url='http://a.example/x',
                                           platform=self.p, heat_score=0, published_at=timezone.now())

    def test_aggregates_by_day_and_platform(self):
        now = timezone.now()
        HeatSnapshot.objects.create(article=self.a, heat=100, captured_at=now)
        HeatSnapshot.objects.create(article=self.a, heat=120,
                                    captured_at=now - timedelta(days=1))
        resp = self.client.get('/api/heat-history/?days=7')
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(resp.data['days'], 7)
        points = resp.data['points']
        self.assertEqual(len(points), 2)
        newest = points[-1]
        self.assertEqual(newest['count'], 1)
        self.assertEqual(newest['total_heat'], 100)
        self.assertEqual(newest['platforms'].get('t'), 100)

    def test_days_clamped_to_30(self):
        resp = self.client.get('/api/heat-history/?days=999')
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(resp.data['days'], 30)
```

- [ ] **Step 2: 跑测试确认失败**

Run: `.venv\Scripts\python.exe -X utf8 manage.py test myapp.tests.test_heat_history -v 2`
Expected: FAIL —— 404（路由不存在）

- [ ] **Step 3: 实现 views.py**

第 6 行 `from django.db.models import Sum` 改为 `from django.db.models import Count, Sum`；在 `myapp.models` 导入块加入 `HeatSnapshot`；在 `trend_overview` 函数后追加：

```python
@api_view(['GET'])
def heat_history(request):
    """热度历史：按日聚合 HeatSnapshot（上榜数/热度总和/各平台热度）。"""
    try:
        days = int(request.query_params.get('days', 7))
    except (TypeError, ValueError):
        days = 7
    days = max(1, min(days, 30))
    since = timezone.now() - timezone.timedelta(days=days)
    snaps = HeatSnapshot.objects.filter(captured_at__gte=since)

    day_expr = "to_char(captured_at AT TIME ZONE 'Asia/Shanghai', 'YYYY-MM-DD')"
    by_day = list(snaps.extra(select={'date': day_expr})
                  .values('date')
                  .annotate(count=Count('id'), total_heat=Sum('heat'))
                  .order_by('date'))
    by_platform = list(snaps.extra(select={'date': day_expr})
                       .values('date', 'article__platform__slug')
                       .annotate(heat=Sum('heat')))
    pf_map: dict[str, dict[str, int]] = {}
    for row in by_platform:
        pf_map.setdefault(row['date'], {})[row['article__platform__slug']] = row['heat']
    points = [
        {'date': r['date'], 'count': r['count'], 'total_heat': r['total_heat'],
         'platforms': pf_map.get(r['date'], {})}
        for r in by_day
    ]
    return Response({'days': days, 'points': points})
```

- [ ] **Step 4: 注册 urls.py**

`from myapp.views import (...)` 列表加 `heat_history`；`urlpatterns` 中（`trends/` 后）加：

```python
    path('heat-history/', heat_history, name='heat-history'),
```

- [ ] **Step 5: 跑测试确认通过**

Run: `.venv\Scripts\python.exe -X utf8 manage.py test myapp.tests.test_heat_history -v 1`
Expected: PASS

- [ ] **Step 6: 全量回归**

Run: `.venv\Scripts\python.exe -X utf8 manage.py test myapp.tests`
Expected: 全部通过

- [ ] **Step 7: 提交**

```bash
git add myapp/views.py myapp/urls.py myapp/tests/test_heat_history.py
git commit -m "feat(api): 热度历史端点 /api/heat-history/?days=N — 按日聚合 HeatSnapshot(上榜数/热度总和/各平台热度)"
```

---

## 阶段 B：前端基础

### Task 4: 依赖 + 设计令牌 + chartTheme

**Files:**
- Modify: `frontend/package.json`（`npm i` 自动）
- Modify: `frontend/src/assets/styles/variables.css`
- Create: `frontend/src/utils/chartTheme.js`

**Interfaces:**
- Produces: `getChartColors() -> {text, axis, split, blue, cyan, amber, purple, palette[]}`；CSS 令牌 `--color-heat`
- Consumes: 现有 design tokens（light/dark 双盘）

- [ ] **Step 1: 安装依赖**

Run: `cd frontend && npm i echarts-wordcloud lucide-vue-next`
Expected: 成功；`package.json` 新增两依赖

- [ ] **Step 2: 更新 variables.css**

light 盘（`#2563eb` 行附近）加一行：

```css
  --color-heat: #d97706;          /* 琥珀强调（热度/上升/新增高亮） */
```

dark 盘（`--color-ai` 行附近）加一行：

```css
  --color-heat: #fbbf24;
```

- [ ] **Step 3: 新建 `frontend/src/utils/chartTheme.js`**

```js
// ECharts 颜色主题：跟随站点 html[data-theme]，浅/深两套，与 variables.css 令牌对齐
export function getChartColors() {
  const dark = document.documentElement.dataset.theme === 'dark'
  return {
    text: dark ? '#a8b1bd' : '#64748b',
    axis: dark ? 'rgba(255,255,255,0.12)' : '#e3e9f2',
    split: dark ? 'rgba(255,255,255,0.08)' : '#f1f5f9',
    blue: dark ? '#4f7cff' : '#2563eb',
    cyan: dark ? '#22b8d4' : '#06b6d4',
    amber: dark ? '#fbbf24' : '#d97706',
    purple: dark ? '#a78bfa' : '#7c3aed',
    palette: dark
      ? ['#4f7cff', '#22b8d4', '#a78bfa', '#fbbf24', '#34d399', '#f87171']
      : ['#2563eb', '#06b6d4', '#7c3aed', '#d97706', '#16a34a', '#dc2626'],
  }
}
```

- [ ] **Step 4: 构建校验**

Run: `cd frontend && npm run build`
Expected: 成功（无未解析依赖）

- [ ] **Step 5: 提交**

```bash
git add frontend/package.json frontend/package-lock.json frontend/src/assets/styles/variables.css frontend/src/utils/chartTheme.js
git commit -m "feat(frontend): 依赖(echarts-wordcloud/lucide-vue-next) + 琥珀强调令牌 --color-heat + chartTheme 工具"
```

---

### Task 5: API 客户端新增

**Files:**
- Modify: `frontend/src/api/index.js`

**Interfaces:**
- Produces: `getRelated(id) -> Promise<{results: []}>`；`getHeatHistory(days=7) -> Promise<{days, points}>`

- [ ] **Step 1: 追加两个函数**（`getTrends` 之后）

```js
export function getRelated(id) {
  return api.get(`/articles/${id}/related/`).then(r => r.data)
}

export function getHeatHistory(days = 7) {
  return api.get('/heat-history/', { params: { days } }).then(r => r.data)
}
```

- [ ] **Step 2: 构建校验**

Run: `cd frontend && npm run build`
Expected: 成功

- [ ] **Step 3: 提交**

```bash
git add frontend/src/api/index.js
git commit -m "feat(frontend): api 客户端新增 getRelated / getHeatHistory"
```

---

### Task 6: 动画基础设施（composables + 路由过渡 + 指令注册）

**Files:**
- Create: `frontend/src/composables/useCountUp.js`
- Create: `frontend/src/composables/useScrollReveal.js`（v-reveal 指令）
- Modify: `frontend/src/main.js`（注册 v-reveal）
- Modify: `frontend/src/assets/styles/global.css`（路由过渡 + reveal 样式 + reduced-motion）

**Interfaces:**
- Produces: `useCountUp(target, duration=400) -> {display: Ref<number>}`；全局指令 `v-reveal`；CSS 类 `.reveal/.revealed`、`.page-fade-*`（供 Task 8 的 MainLayout 使用）
- Consumes: Vue 3（`requestAnimationFrame` / `IntersectionObserver`）

- [ ] **Step 1: 新建 `useCountUp.js`**

```js
import { ref, onMounted, onBeforeUnmount } from 'vue'

// KPI 数字滚动：useCountUp(328) → { display }，400ms ease-out，只动数值不触发布局
export function useCountUp(target, duration = 400) {
  const display = ref(0)
  let raf = null

  function run() {
    const to = Number(target) || 0
    const start = performance.now()
    cancelAnimationFrame(raf)
    function tick(now) {
      const p = Math.min((now - start) / duration, 1)
      const eased = 1 - Math.pow(1 - p, 3)
      display.value = Math.round(to * eased)
      if (p < 1) raf = requestAnimationFrame(tick)
    }
    raf = requestAnimationFrame(tick)
  }

  onMounted(run)
  onBeforeUnmount(() => cancelAnimationFrame(raf))
  return display
}
```

- [ ] **Step 2: 新建 `useScrollReveal.js`（v-reveal 指令）**

```js
// v-reveal：元素进入视口时加 .revealed（配合 global.css 的 .reveal 过渡）。
// 元素须自带 .reveal 类；尊重 prefers-reduced-motion（CSS 层关闭过渡）。
let observer = null

function ensureObserver() {
  if (observer) return observer
  observer = new IntersectionObserver((entries) => {
    for (const e of entries) {
      if (e.isIntersecting) {
        e.target.classList.add('revealed')
        observer.unobserve(e.target)
      }
    }
  }, { rootMargin: '0px 0px -40px', threshold: 0.05 })
  return observer
}

export default {
  mounted(el) {
    if (!('IntersectionObserver' in window)) {
      el.classList.add('revealed')
      return
    }
    ensureObserver().observe(el)
  },
  unmounted(el) {
    observer?.unobserve(el)
  },
}
```

- [ ] **Step 3: main.js 注册指令**

```js
import vReveal from './composables/useScrollReveal'
// ...
const app = createApp(App)
app.directive('reveal', vReveal)
app.use(createPinia())
app.use(router)
app.mount('#app')
```

- [ ] **Step 4: global.css 追加全局样式**（文件末尾）

```css
/* ---- 路由过渡（MainLayout 内 <router-view> 使用）---- */
.page-fade-enter-active,
.page-fade-leave-active {
  transition: opacity 0.2s ease, transform 0.2s ease;
}
.page-fade-enter-from {
  opacity: 0;
  transform: translateY(8px);
}
.page-fade-leave-to {
  opacity: 0;
}

/* ---- 滚动入场（v-reveal 指令 + .reveal 类）---- */
.reveal {
  opacity: 0;
  transform: translateY(12px);
  transition: opacity 0.3s ease, transform 0.3s ease;
}
.reveal.revealed {
  opacity: 1;
  transform: none;
}
@media (prefers-reduced-motion: reduce) {
  .page-fade-enter-active,
  .page-fade-leave-active,
  .reveal {
    transition: none;
  }
  .page-fade-enter-from,
  .page-fade-leave-to,
  .reveal {
    opacity: 1;
    transform: none;
  }
}
```

- [ ] **Step 5: 构建校验**

Run: `cd frontend && npm run build`
Expected: 成功

- [ ] **Step 6: 提交**

```bash
git add frontend/src/composables frontend/src/main.js frontend/src/assets/styles/global.css
git commit -m "feat(frontend): 动画基础设施 — useCountUp + v-reveal 指令 + 路由过渡/reveal CSS + reduced-motion"
```

---

### Task 7: ECharts 图表组件封装

**Files:**
- Create: `frontend/src/components/charts/BaseChart.vue`
- Create: `frontend/src/components/charts/LineChart.vue`
- Create: `frontend/src/components/charts/DonutChart.vue`
- Create: `frontend/src/components/charts/BarChart.vue`
- Create: `frontend/src/components/charts/WordCloud.vue`

**Interfaces:**
- Consumes: `getChartColors()`（Task 4）
- Produces: `BaseChart(props: {option, height})`；`LineChart({data:[{date,value}], height, color?})`；`DonutChart({data:[{name,value}], height})`；`BarChart({categories:[], values:[], height})`；`WordCloud({words:[{name,value}], height})`
- 全部自动适配深浅色（监听 `document.documentElement.dataset.theme` 变化重渲染）

- [ ] **Step 1: 新建 `BaseChart.vue`**

```vue
<template>
  <div ref="el" :style="{ height }"></div>
</template>

<script setup>
import { ref, onMounted, onBeforeUnmount, watch } from 'vue'
import * as echarts from 'echarts/core'
import { LineChart, BarChart, PieChart } from 'echarts/charts'
import {
  GridComponent, TooltipComponent, LegendComponent, TitleComponent,
} from 'echarts/components'
import { CanvasRenderer } from 'echarts/renderers'
import { getChartColors } from '../../utils/chartTheme'

echarts.use([
  LineChart, BarChart, PieChart,
  GridComponent, TooltipComponent, LegendComponent, TitleComponent,
  CanvasRenderer,
])

const props = defineProps({
  option: { type: Object, required: true },
  height: { type: String, default: '220px' },
})

const el = ref(null)
let chart = null
let ro = null

function render() {
  if (!chart) return
  const c = getChartColors()
  chart.setOption({
    animationDuration: 400,
    color: c.palette,
    textStyle: { color: c.text },
    ...props.option,
  }, true)
}

onMounted(() => {
  chart = echarts.init(el.value)
  render()
  if (window.ResizeObserver) {
    ro = new ResizeObserver(() => chart && chart.resize())
    ro.observe(el.value)
  }
})
onBeforeUnmount(() => {
  ro?.disconnect()
  chart?.dispose()
  chart = null
})
watch(() => props.option, render, { deep: true })
watch(() => document.documentElement.dataset.theme, render)
</script>
```

- [ ] **Step 2: 新建 `LineChart.vue`**

```vue
<template>
  <BaseChart :option="option" :height="height" />
</template>

<script setup>
import { computed } from 'vue'
import BaseChart from './BaseChart.vue'
import { getChartColors } from '../../utils/chartTheme'

const props = defineProps({
  data: { type: Array, required: true }, // [{date, value}]
  height: { type: String, default: '220px' },
  color: { type: String, default: null },
})

const option = computed(() => {
  const c = getChartColors()
  const color = props.color || c.blue
  return {
    grid: { left: 44, right: 12, top: 18, bottom: 26 },
    tooltip: { trigger: 'axis' },
    xAxis: {
      type: 'category',
      data: props.data.map(d => d.date),
      axisLine: { lineStyle: { color: c.axis } },
      axisLabel: { color: c.text, fontSize: 10 },
    },
    yAxis: {
      type: 'value',
      splitLine: { lineStyle: { color: c.split } },
      axisLabel: { color: c.text, fontSize: 10 },
    },
    series: [{
      type: 'line',
      smooth: true,
      showSymbol: false,
      data: props.data.map(d => d.value),
      lineStyle: { width: 2, color },
      areaStyle: {
        color: {
          type: 'linear', x: 0, y: 0, x2: 0, y2: 1,
          colorStops: [
            { offset: 0, color: color + '55' },
            { offset: 1, color: color + '08' },
          ],
        },
      },
    }],
  }
})
</script>
```

- [ ] **Step 3: 新建 `DonutChart.vue`**

```vue
<template>
  <BaseChart :option="option" :height="height" />
</template>

<script setup>
import { computed } from 'vue'
import BaseChart from './BaseChart.vue'

const props = defineProps({
  data: { type: Array, required: true }, // [{name, value}]
  height: { type: String, default: '160px' },
})

const option = computed(() => ({
  tooltip: { trigger: 'item', formatter: '{b}: {c} ({d}%)' },
  legend: { bottom: 0, icon: 'circle', itemWidth: 8, itemHeight: 8, textStyle: { fontSize: 11 } },
  series: [{
    type: 'pie',
    radius: ['52%', '72%'],
    center: ['50%', '42%'],
    itemStyle: { borderRadius: 4, borderWidth: 2 },
    label: { show: false },
    labelLine: { show: false },
    data: props.data,
  }],
}))
</script>
```

- [ ] **Step 4: 新建 `BarChart.vue`**

```vue
<template>
  <BaseChart :option="option" :height="height" />
</template>

<script setup>
import { computed } from 'vue'
import BaseChart from './BaseChart.vue'

const props = defineProps({
  categories: { type: Array, required: true },
  values: { type: Array, required: true },
  height: { type: String, default: '160px' },
})

const option = computed(() => ({
  grid: { left: 44, right: 12, top: 16, bottom: 24 },
  tooltip: { trigger: 'axis' },
  xAxis: {
    type: 'category',
    data: props.categories,
    axisLine: { show: false },
    axisTick: { show: false },
    axisLabel: { fontSize: 10 },
  },
  yAxis: { type: 'value', splitLine: { lineStyle: { opacity: 0.5 } }, axisLabel: { fontSize: 10 } },
  series: [{
    type: 'bar',
    data: props.values,
    barMaxWidth: 32,
    itemStyle: { borderRadius: [4, 4, 0, 0] },
  }],
}))
</script>
```

- [ ] **Step 5: 新建 `WordCloud.vue`**（词云需自注册，独立 init）

```vue
<template>
  <div ref="el" :style="{ height }"></div>
</template>

<script setup>
import { ref, onMounted, onBeforeUnmount, watch } from 'vue'
import * as echarts from 'echarts/core'
import { CanvasRenderer } from 'echarts/renderers'
import { TooltipComponent } from 'echarts/components'
import { WordCloudChart } from 'echarts-wordcloud'
import { getChartColors } from '../../utils/chartTheme'

echarts.use([CanvasRenderer, TooltipComponent, WordCloudChart])

const props = defineProps({
  words: { type: Array, required: true }, // [{name, value}]
  height: { type: String, default: '150px' },
})

const el = ref(null)
let chart = null

function render() {
  if (!chart) return
  const c = getChartColors()
  chart.setOption({
    tooltip: { show: false },
    series: [{
      type: 'wordCloud',
      shape: 'circle',
      width: '100%',
      height: '100%',
      sizeRange: [11, 24],
      rotationRange: [0, 0],
      gridSize: 6,
      textStyle: { fontFamily: 'inherit' },
      emphasis: { textStyle: { fontWeight: 'bold' } },
      data: props.words.map(w => ({
        name: w.name,
        value: w.value,
        textStyle: { color: c.palette[(w.value % c.palette.length)] },
      })),
    }],
  }, true)
}

onMounted(() => {
  chart = echarts.init(el.value)
  render()
})
onBeforeUnmount(() => { chart?.dispose(); chart = null })
watch(() => props.words, render, { deep: true })
watch(() => document.documentElement.dataset.theme, render)
</script>
```

- [ ] **Step 6: 构建校验**

Run: `cd frontend && npm run build`
Expected: 成功（无模块解析错误）

- [ ] **Step 7: 提交**

```bash
git add frontend/src/components/charts
git commit -m "feat(frontend): ECharts 图表封装 — BaseChart/LineChart/DonutChart/BarChart/WordCloud, 深浅色自动适配"
```

---

## 阶段 C：Shell 与首页

### Task 8: MainLayout 重构（品牌 + 侧栏 168px/64px + 顶栏 tab + 内容 1600px + 路由过渡）

**Files:**
- Modify: `frontend/src/components/MainLayout.vue`
- Modify: `frontend/src/components/PlatformTabs.vue`（可选：compact 视觉微调，见 Step 3 说明）

**Interfaces:**
- Consumes: `lucide-vue-next`（Task 4）、`.page-fade-*` CSS（Task 6）
- Produces: 全局布局——侧栏默认 168px（图标+文字）可收起 64px；顶栏品牌「🔥 热点资讯」+ 分类 tab（资讯总览/各平台/要闻）；`shell-content` 内 `<router-view>` 包 `<transition name="page-fade">`

- [ ] **Step 1: 模板替换顶栏与侧栏**

将 `<aside class="sidebar" ...>` 内 logo 区改为纯导航（品牌移入顶栏）：

```html
    <!-- 侧栏（默认 168px 图标+文字，可收起 64px） -->
    <aside class="sidebar" :class="{ collapsed: sidebarCollapsed, open: sidebarOpen }">
      <div class="sidebar-head">
        <span class="logo-text nav-label">热点资讯</span>
        <button class="collapse-btn" :title="sidebarCollapsed ? '展开侧栏' : '收起侧栏'" @click="toggleSidebarCollapsed">
          <svg width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2">
            <path v-if="!sidebarCollapsed" d="M15 6l-6 6 6 6"/>
            <path v-else d="M9 6l6 6-6 6"/>
          </svg>
        </button>
      </div>

      <nav class="side-nav">
        <router-link to="/" class="nav-item" @click="closeSidebar">
          <Home class="nav-icon" :size="18"/><span class="nav-label">热点资讯</span>
        </router-link>
        <router-link to="/news" class="nav-item" @click="closeSidebar">
          <Newspaper class="nav-icon" :size="18"/><span class="nav-label">今日要闻</span>
        </router-link>
        <router-link to="/ai" class="nav-item" @click="closeSidebar">
          <Bot class="nav-icon" :size="18"/><span class="nav-label">AI 工作台</span>
        </router-link>
        <button class="nav-item" :class="{ collecting }" :disabled="collecting" @click="handleCollect">
          <Download class="nav-icon" :size="18"/>
          <span class="nav-label">{{ collecting ? '采集中…' : '一键采集' }}</span>
        </button>
        <router-link to="/collection" class="nav-item" @click="closeSidebar">
          <BarChart2 class="nav-icon" :size="18"/><span class="nav-label">采集状态</span>
        </router-link>
      </nav>

      <div class="sidebar-foot">
        <button class="nav-item" @click="showSettings = true">
          <Settings class="nav-icon" :size="18"/><span class="nav-label">设置</span>
        </button>
      </div>
    </aside>
```

顶栏替换为「品牌 + 分类 tab」：

```html
      <header class="topbar">
        <button class="hamburger" aria-label="菜单" @click="toggleSidebar">☰</button>
        <router-link to="/" class="topbar-brand">
          <span class="brand-icon">🔥</span><span class="brand-name">热点资讯</span>
        </router-link>

        <!-- 分类 tab：仅 首页/平台/要闻 路由显示 -->
        <div v-if="['home', 'platform', 'news'].includes(route.name)" class="topbar-platforms">
          <div class="topbar-tabs">
            <button class="overview-tab" :class="{ active: route.name === 'home' }" @click="router.push('/')">
              🔥 资讯总览
            </button>
            <PlatformTabs
              :platforms="hotPlatforms"
              :active-slug="route.name === 'platform' ? String(route.params.slug || '') : ''"
              compact
              @select="onPlatformSelect"
            />
            <button class="overview-tab" :class="{ active: route.name === 'news' }" @click="router.push('/news')">
              📰 要闻
            </button>
          </div>
        </div>

        <h1 v-else class="page-title">{{ pageTitle }}</h1>
      </header>
```

`shell-content` 内 `<router-view />` 改为：

```html
      <main class="shell-content">
        <router-view v-slot="{ Component }">
          <transition name="page-fade" mode="out-in">
            <component :is="Component" />
          </transition>
        </router-view>
      </main>
```

- [ ] **Step 2: 脚本替换**

顶部 import 增加 lucide 图标与 `TITLES` 更新：

```js
import { Home, Newspaper, Bot, Download, BarChart2, Settings } from 'lucide-vue-next'

const TITLES = {
  home: '资讯总览',
  platform: '平台热榜',
  news: '今日要闻',
  'article-detail': '热点详情',
  'ai-workbench': 'AI 工作台',
  collection: '采集状态',
  'not-found': '页面未找到',
}
```

`SIDEBAR_KEY` 沿用 `'hot-topics-sidebar'`（保留已有持久化）。`pageTitle` 逻辑不变。

- [ ] **Step 3: 样式调整**

```css
.sidebar {
  width: 168px;          /* 200px → 168px（图标+文字） */
}
.sidebar.collapsed {
  width: 64px;           /* 收起为纯图标 */
}
.topbar-brand {
  display: flex;
  align-items: center;
  gap: 8px;
  flex: none;
  font-size: 16px;
  font-weight: 700;
  color: var(--text-primary);
}
.brand-icon { font-size: 18px; }
.topbar {
  gap: 16px;
}
.shell-content {
  flex: 1;
  padding: 20px 24px;
}
```

移动端断点（`max-width: 768px`）保持抽屉逻辑，宽度改 `168px !important`。删除原 `.page-title` 在 tab 路由下的展示冲突（tab 路由已用 tabs，非 tab 路由用 `page-title`，样式保留）。

> `PlatformTabs` compact 样式若与顶栏 pill 不协调，微调其内外边距即可（属可选，不阻塞）。

- [ ] **Step 4: 构建 + 浏览器目检**

Run: `cd frontend && npm run build`；起服务 `npm run dev -- --host 0.0.0.0 --port 5175` 浏览器看首页
Expected: 侧栏 168px 文字导航、收起后 64px 图标、顶栏品牌+tab、路由切换有 fade 过渡

- [ ] **Step 5: 提交**

```bash
git add frontend/src/components/MainLayout.vue
git commit -m "feat(frontend): Shell 重构 — 品牌热点资讯/lucide 图标/侧栏168px可收64px/顶栏分类tab/路由过渡/内容区加宽"
```

---

### Task 9: FeedCard 改写为列表式缩略图卡片

**Files:**
- Modify: `frontend/src/components/FeedCard.vue`（整体替换模板/脚本/样式）
- Modify: `frontend/src/components/FeedGrid.vue`（网格改单列列表，适配列表卡片）

**Interfaces:**
- Consumes: `article` 含 `cover_image / platform_color / platform_icon / platform_name / heat_score / ai_keywords / summary`
- Produces: `FeedCard(props: {article})`，点击跳 `/article/:id`；列表式横排卡片

- [ ] **Step 1: 重写 FeedCard.vue 模板**

```vue
<template>
  <article class="feed-row" @click="go">
    <div class="feed-thumb" :style="thumbStyle">
      <img
        v-if="img && !imgBroken"
        :src="img"
        :alt="article.title"
        loading="lazy"
        @error="imgBroken = true"
      />
      <span v-else class="thumb-fallback">{{ article.platform_icon }}</span>
    </div>
    <div class="feed-body">
      <h3 class="feed-title">{{ article.title }}</h3>
      <p v-if="article.summary" class="feed-summary">{{ article.summary }}</p>
      <div class="feed-meta">
        <span class="tag" :style="tagStyle">{{ article.platform_icon }} {{ article.platform_name }}</span>
        <span class="heat">🔥 {{ fmtHeat(article.heat_score) }}</span>
        <span v-for="kw in (article.ai_keywords || []).slice(0, 3)" :key="kw" class="kw">#{{ kw }}</span>
      </div>
    </div>
  </article>
</template>
```

- [ ] **Step 2: 重写 FeedCard.vue 脚本**

```vue
<script setup>
import { ref, computed } from 'vue'
import { useRouter } from 'vue-router'

const props = defineProps({
  article: { type: Object, required: true },
})

const router = useRouter()
const imgBroken = ref(false)

const img = computed(() => props.article.cover_image || '')
const color = computed(() => props.article.platform_color || '#2563eb')

const thumbStyle = computed(() => ({
  background: `linear-gradient(135deg, ${color.value}, ${color.value}88)`,
}))
const tagStyle = computed(() => ({ borderColor: color.value + '40', color: color.value }))

function fmtHeat(h) {
  if (h == null) return '—'
  return h >= 10000 ? (h / 10000).toFixed(1) + '万' : String(h)
}
function go() {
  router.push(`/article/${props.article.id}`)
}
</script>
```

- [ ] **Step 3: 重写 FeedCard.vue 样式**（替换 `<style scoped>`）

```css
.feed-row {
  display: flex;
  gap: 12px;
  padding: 12px 14px;
  border-bottom: 1px solid var(--border-color);
  cursor: pointer;
  transition: background 0.2s ease, transform 0.2s ease;
}
.feed-row:hover {
  background: var(--bg-card-hover);
  transform: translateY(-2px);
}
.feed-row:active {
  transform: scale(0.98);
}
.feed-row:last-child {
  border-bottom: none;
}
.feed-thumb {
  flex: none;
  width: 88px;
  height: 64px;
  border-radius: 6px;
  overflow: hidden;
  display: flex;
  align-items: center;
  justify-content: center;
  color: #fff;
}
.feed-thumb img {
  width: 100%;
  height: 100%;
  object-fit: cover;
  display: block;
}
.thumb-fallback {
  font-size: 20px;
  opacity: 0.9;
}
.feed-body {
  flex: 1;
  min-width: 0;
}
.feed-title {
  font-size: 14px;
  font-weight: 700;
  line-height: 1.5;
  color: var(--text-primary);
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}
.feed-summary {
  font-size: 12px;
  color: var(--text-muted);
  line-height: 1.6;
  margin: 3px 0 6px;
  display: -webkit-box;
  -webkit-line-clamp: 2;
  -webkit-box-orient: vertical;
  overflow: hidden;
}
.feed-meta {
  display: flex;
  align-items: center;
  gap: 8px;
  font-size: 11px;
}
.tag {
  padding: 1px 8px;
  border-radius: 8px;
  border: 1px solid;
  font-weight: 500;
}
.heat {
  color: var(--color-heat);
  font-weight: 700;
}
.kw {
  color: var(--text-muted);
}
```

- [ ] **Step 4: FeedGrid 改单列**（网格类改列表，其余保留）

```css
.grid {
  display: block;   /* 原来 2 列网格 → 单列列表 */
  border: 1px solid var(--border-color);
  border-radius: var(--radius-card);
  background: var(--bg-card);
  overflow: hidden;
}
```

- [ ] **Step 5: 构建校验**

Run: `cd frontend && npm run build`
Expected: 成功

- [ ] **Step 6: 提交**

```bash
git add frontend/src/components/FeedCard.vue frontend/src/components/FeedGrid.vue
git commit -m "feat(frontend): FeedCard 改写为列表式缩略图卡片 — og:image+平台色块占位/热度琥珀/hover lift; FeedGrid 单列化"
```

---

### Task 10: StatsStrip 增强（KPI + 迷你走势 + count-up）

**Files:**
- Modify: `frontend/src/components/StatsStrip.vue`

**Interfaces:**
- Consumes: `stats`（在 Task 11 由 HomeView 传入扩展字段）+ `sparkline: [{date, value}]`
- Produces: `StatsStrip(props: {stats, sparkline})`——KPI 数字 count-up + 顶部小折线

- [ ] **Step 1: 重写 StatsStrip.vue**

```vue
<template>
  <div class="stats-strip">
    <div v-for="cell in cells" :key="cell.key" class="stat">
      <span class="stat-num" :class="cell.tone">{{ cell.display }}</span>
      <span class="stat-label">{{ cell.label }}</span>
    </div>
    <div v-if="sparkline.length > 1" class="stat spark-cell">
      <svg class="spark" viewBox="0 0 120 32" preserveAspectRatio="none">
        <polyline
          :points="sparkPoints"
          fill="none"
          stroke="var(--color-heat)"
          stroke-width="1.6"
          stroke-linejoin="round"
        />
      </svg>
      <span class="stat-label">近 7 日热度</span>
    </div>
    <router-link to="/collection" class="stat-link">采集状态 ›</router-link>
  </div>
</template>

<script setup>
import { computed } from 'vue'
import { useCountUp } from '../composables/useCountUp'

const props = defineProps({
  stats: { type: Object, default: () => ({}) },
  sparkline: { type: Array, default: () => [] },
})

const total = useCountUp(props.stats.total ?? 0)
const platformCount = useCountUp(props.stats.platformCount ?? 0)
const healthy = useCountUp(props.stats.healthy ?? 0)
const totalHeat = useCountUp(props.stats.totalHeat ?? 0)
const addedToday = useCountUp(props.stats.addedToday ?? 0)

const cells = computed(() => [
  { key: 'total', label: '今日热点', display: total.value },
  { key: 'platform', label: '接入平台', display: platformCount.value },
  { key: 'healthy', label: '源正常', display: healthy.value, tone: 'ok' },
  { key: 'heat', label: '总热度', display: totalHeat.value },
  { key: 'added', label: '今日新增', display: addedToday.value, tone: 'heat' },
])

const sparkPoints = computed(() => {
  const vals = props.sparkline.map(d => d.value)
  if (vals.length < 2) return ''
  const min = Math.min(...vals)
  const max = Math.max(...vals)
  const range = max - min || 1
  const W = 120
  const H = 28
  return vals.map((v, i) => `${(i / (vals.length - 1)) * W},${H - 3 - ((v - min) / range) * (H - 6)}`).join(' ')
})
</script>
```

- [ ] **Step 2: 追加样式**（原样式保留，追加）

```css
.stat-num.heat { color: var(--color-heat); }
.spark-cell { min-width: 120px; }
.spark {
  width: 100%;
  height: 28px;
}
```

- [ ] **Step 3: 构建校验**

Run: `cd frontend && npm run build`
Expected: 成功

- [ ] **Step 4: 提交**

```bash
git add frontend/src/components/StatsStrip.vue
git commit -m "feat(frontend): StatsStrip 增强 — KPI count-up + 总热度/今日新增 + 近7日热度迷你走势"
```

---

### Task 11: HomeView 重构 + DashboardPanel（Bento 右栏）

**Files:**
- Create: `frontend/src/components/DashboardPanel.vue`
- Create: `frontend/src/components/chat/AiTrendCard.vue`（AI 趋势解读卡：摘要+关键词+情感）
- Modify: `frontend/src/views/HomeView.vue`

**Interfaces:**
- Consumes: `getArticles / getTrends / getNewsDigest / getHeatHistory / collection-status`；`FeedCard / StatsStrip / DashboardPanel / LineChart / DonutChart / BarChart / WordCloud / AiTrendCard`（图表来自 Task 7）
- Produces: `DashboardPanel(props: {title, icon})`（slots 承载）；`AiTrendCard(props: {data: trends})`
- Home 右栏 Bento：AI 趋势解读（全宽）+ 热度总趋势（大，2 行）+ 情感环形 + 平台对比 + 关键词云

- [ ] **Step 1: 新建 `DashboardPanel.vue`**

```vue
<template>
  <section class="dash-panel reveal" v-reveal>
    <header class="dash-head">
      <span class="dash-icon">{{ icon }}</span>
      <span class="dash-title">{{ title }}</span>
      <slot name="extra" />
    </header>
    <div class="dash-body">
      <slot />
    </div>
  </section>
</template>

<script setup>
defineProps({
  title: { type: String, required: true },
  icon: { type: String, default: '📊' },
})
</script>

<style scoped>
.dash-panel {
  background: var(--bg-card);
  border: 1px solid var(--border-color);
  border-radius: var(--radius-card);
  padding: 12px;
}
.dash-head {
  display: flex;
  align-items: center;
  gap: 6px;
  margin-bottom: 10px;
}
.dash-icon { font-size: 15px; }
.dash-title {
  font-size: 13px;
  font-weight: 700;
  color: var(--text-primary);
}
.dash-body {
  font-size: 12px;
}
</style>
```

- [ ] **Step 2: 新建 `AiTrendCard.vue`**

```vue
<template>
  <DashboardPanel title="AI 趋势解读" icon="🤖">
    <p v-if="summary" class="trend-text">{{ summary }}</p>
    <div v-if="keywords.length" class="kw-row">
      <span v-for="k in keywords" :key="k" class="kw-tag">{{ k }}</span>
    </div>
    <div v-if="sentiment" class="sent-row">
      <span class="sent" :class="'s-' + sentiment.positive">😊 {{ sentiment.positive || 0 }}</span>
      <span class="sent" :class="'s-' + sentiment.neutral">😐 {{ sentiment.neutral || 0 }}</span>
      <span class="sent" :class="'s-' + sentiment.negative">😟 {{ sentiment.negative || 0 }}</span>
    </div>
  </DashboardPanel>
</template>

<script setup>
import { computed } from 'vue'
import DashboardPanel from './DashboardPanel.vue'

const props = defineProps({
  data: { type: Object, default: null },
})

const summary = computed(() => props.data?.trend_summaries?.[0] || '')
const keywords = computed(() => (props.data?.top_keywords || []).slice(0, 8))
const sentiment = computed(() => props.data?.sentiment || null)
</script>

<style scoped>
.trend-text { font-size: 12px; line-height: 1.75; color: var(--text-secondary); margin-bottom: 8px; }
.kw-row { display: flex; flex-wrap: wrap; gap: 4px; margin-bottom: 8px; }
.kw-tag { font-size: 10px; padding: 1px 8px; border-radius: 10px; background: var(--bg-primary); border: 1px solid var(--border-color); color: var(--text-secondary); }
.sent-row { display: flex; gap: 12px; font-size: 11px; color: var(--text-muted); }
.sent.s-positive { color: var(--color-success); }
.sent.s-neutral { color: var(--text-muted); }
.sent.s-negative { color: var(--color-error); }
</style>
```

- [ ] **Step 3: HomeView 数据加载扩展**

script 中 `onMounted` 增加 heat-history 拉取，并计算 stats 扩展字段与看板数据：

```js
import { getArticles, getPlatforms, getNewsDigest, getTrends, getHeatHistory } from '../api'
import DashboardPanel from '../components/DashboardPanel.vue'
import AiTrendCard from '../components/chat/AiTrendCard.vue'
import LineChart from '../components/charts/LineChart.vue'
import DonutChart from '../components/charts/DonutChart.vue'
import BarChart from '../components/charts/BarChart.vue'
import WordCloud from '../components/charts/WordCloud.vue'
import FeedCard from '../components/FeedCard.vue'

const heatHistory = ref({ points: [] })
const trends = ref(null)
const addedToday = ref(0)
const totalHeat = ref(0)

const sparkline = computed(() =>
  (heatHistory.value.points || []).map(p => ({ date: p.date.slice(5), value: p.total_heat }))
)
const heatTrendData = computed(() =>
  (heatHistory.value.points || []).map(p => ({ date: p.date.slice(5), value: p.total_heat }))
)
const platformCompare = computed(() => {
  const last = (heatHistory.value.points || []).at(-1)
  const pf = last?.platforms || {}
  return { categories: Object.keys(pf), values: Object.values(pf) }
})
const sentimentData = computed(() => {
  const s = trends.value?.sentiment
  if (!s) return []
  return [
    { name: '正面', value: s.positive || 0 },
    { name: '中性', value: s.neutral || 0 },
    { name: '负面', value: s.negative || 0 },
  ]
})
const wordCloudWords = computed(() =>
  (trends.value?.top_keywords || []).map((k, i) => ({ name: k, value: 100 - i * 5 }))
)
```

`onMounted` 中 `Promise.all` 追加：

```js
const [col, arts, tr, hh] = await Promise.all([
  api.get('/collection-status/').then(r => r.data).catch(() => ({ sources: [] })),
  getArticles({ ordering: '-heat_score', page_size: 30 }).catch(() => ({ results: [], count: 0 })),
  getTrends(null).catch(() => null),
  getHeatHistory(7).catch(() => ({ points: [] })),
])
```

并在 stats 计算里补充：

```js
const stats = computed(() => ({
  total: totalCount.value,
  platformCount: platforms.value.length,
  lastCollected: lastCollectedText(),
  healthy: sources.value.filter(s => !s.last_result?.error).length,
  failing: sources.value.filter(s => !!s.last_result?.error).length,
  totalHeat: totalHeat.value,
  addedToday: addedToday.value,
}))
```

`addedToday` / `totalHeat` 由 globalArticles 计算：

```js
const todayStr = new Date().toISOString().slice(0, 10)
addedToday.value = globalArticles.value.filter(a => (a.created_at || '').slice(0, 10) === todayStr).length
totalHeat.value = globalArticles.value.reduce((s, a) => s + (a.heat_score || 0), 0)
```

- [ ] **Step 4: HomeView 模板重构**（main-col 内信息流改为 FeedCard 列表，side-col 改为 Bento 看板）

```html
    <div class="home-layout">
      <div class="main-col">
        <!-- 跨平台最热：列表式缩略图信息流 -->
        <section class="home-section">
          <div class="section-head"><h3 class="section-title">🔥 今日跨平台最热</h3></div>
          <div v-if="hotList.length" class="feed-list">
            <FeedCard v-for="a in hotList" :key="a.id" :article="a" />
          </div>
          <div v-else class="empty">暂无热点数据，运行「一键采集」抓取</div>
        </section>

        <!-- 今日要闻（沿用，样式微调） -->
        <section class="home-section">
          <div class="section-head news-head">
            <h3 class="section-title">📰 今日要闻</h3>
            <router-link to="/news" class="section-more">全部 ›</router-link>
          </div>
          <div v-if="digestHasItems" class="news-blocks">
            <div v-for="blk in digestBlocks" :key="blk.key" v-show="blk.items.length" class="news-sub">
              <h4 class="news-sub-title">{{ blk.title }}</h4>
              <ol class="news-list">
                <li v-for="n in blk.items.slice(0, 5)" :key="n.id" class="news-row">
                  <span class="news-imp" :class="{ hi: n.ai_importance >= 8 }">{{ n.ai_importance }}</span>
                  <a :href="n.source_url" target="_blank" rel="noopener" class="news-title">{{ n.title }}</a>
                  <span class="news-src">{{ n.source_name }}</span>
                  <span v-if="n.cluster_size > 1" class="news-cluster">{{ n.cluster_size }}篇同题</span>
                </li>
              </ol>
            </div>
          </div>
          <div v-else class="empty">暂无资讯，运行「一键采集」后这里会出现每日要闻</div>
        </section>

        <!-- 各平台热榜（更宽网格） -->
        <section class="home-section">
          <div class="section-head"><h3 class="section-title">📊 各平台热榜</h3></div>
          <div class="platform-grid">
            <div v-for="p in platformCards" :key="p.slug" class="platform-card">
              <router-link :to="`/platform/${p.slug}`" class="pc-head">
                <span class="pc-icon">{{ p.icon }}</span>
                <span class="pc-name">{{ p.name }}</span>
                <span class="pc-more">›</span>
              </router-link>
              <ol v-if="p.items.length" class="pc-list">
                <li v-for="(a, i) in p.items" :key="a.id" class="pc-row" @click="goArticle(a)">
                  <span class="pc-rank">{{ i + 1 }}</span>
                  <span class="pc-title">{{ a.title }}</span>
                  <span class="pc-heat">{{ fmtHeat(a.heat_score) }}</span>
                </li>
              </ol>
              <div v-else class="pc-empty">暂无数据</div>
            </div>
          </div>
        </section>
      </div>

      <!-- 右栏：Bento 数据看板 -->
      <div class="side-col">
        <AiTrendCard :data="trends" />
        <div class="bento">
          <div class="bento-big">
            <DashboardPanel title="热度总趋势" icon="📈">
              <LineChart :data="heatTrendData" height="150px" />
            </DashboardPanel>
          </div>
          <div class="bento-cell">
            <DashboardPanel title="情感" icon="💭">
              <DonutChart :data="sentimentData" height="120px" />
            </DashboardPanel>
          </div>
          <div class="bento-cell">
            <DashboardPanel title="平台对比" icon="📊">
              <BarChart :categories="platformCompare.categories" :values="platformCompare.values" height="120px" />
            </DashboardPanel>
          </div>
          <div class="bento-wide">
            <DashboardPanel title="关键词云" icon="🔑">
              <WordCloud :words="wordCloudWords" height="120px" />
            </DashboardPanel>
          </div>
        </div>
      </div>
    </div>
```

- [ ] **Step 5: 样式**——`.feed-list`、`.side-col`（宽度 320px）、`.bento` 网格：

```css
.side-col {
  flex: 0 0 320px;
}
.feed-list {
  border: 1px solid var(--border-color);
  border-radius: var(--radius-card);
  background: var(--bg-card);
  overflow: hidden;
}
.bento {
  display: grid;
  grid-template-columns: 1fr 1fr;
  gap: 10px;
  margin-top: 10px;
}
.bento-big { grid-column: 1 / -1; }
.bento-wide { grid-column: 1 / -1; }
```

删除原 `.hot-list/.hot-row` 相关样式（FeedCard 已接管跨平台最热列表）。

- [ ] **Step 6: 构建 + 浏览器目检**

Run: `cd frontend && npm run build`；浏览器看首页
Expected: 总览条带 sparkline 与 count-up；跨平台最热为列表缩略图；右栏 AI 趋势解读 + Bento 看板（趋势/情感/平台/词云）；滚动看板卡有入场动画

- [ ] **Step 7: 提交**

```bash
git add frontend/src/components/DashboardPanel.vue frontend/src/components/chat/AiTrendCard.vue frontend/src/views/HomeView.vue
git commit -m "feat(frontend): 首页重构 — FeedCard列表式跨平台最热 + 右栏Bento数据看板(AI解读/热度趋势/情感/平台对比/关键词云) + sparkline总览条"
```

---

## 阶段 D：详情与平台页

### Task 12: DetailView 双栏重构

**Files:**
- Modify: `frontend/src/views/DetailView.vue`（整体重写）

**Interfaces:**
- Consumes: `getArticle / getRelated / getArticles`；`LineChart`（Task 7）
- Produces: 双栏详情页——左主栏（扩大摘要正文 + 热度轨迹大图），右栏（AI 解读置顶 + 同平台热榜 + 相关热点）

- [ ] **Step 1: 重写模板**

```vue
<template>
  <div class="detail-layout">
    <div v-if="loading" class="loading">加载中...</div>

    <template v-else-if="article">
      <!-- 左主栏：阅读 -->
      <div class="detail-main">
        <router-link to="/" class="back-link">← 返回资讯总览</router-link>

        <div class="detail-header">
          <span class="platform-badge" :style="{ background: article.platform_color }">
            {{ article.platform_icon }} {{ article.platform_name }}
          </span>
          <span class="heat">🔥 {{ fmtHeat(article.heat_score) }}</span>
        </div>

        <h1 class="detail-title">{{ article.title }}</h1>

        <div class="detail-meta">
          {{ fmtTime(article.published_at) }} · {{ article.platform_name }} ·
          <span v-if="listedFor">{{ listedFor }}上榜</span>
        </div>

        <div class="detail-summary">{{ article.summary }}</div>

        <div v-if="trajectory.length >= 2" class="trajectory-block">
          <div class="trajectory-head">
            <span>📈 热度轨迹</span>
            <span class="trajectory-trend" :class="trendClass">{{ trendText }}</span>
          </div>
          <LineChart :data="trajectoryData" height="140px" />
        </div>

        <div class="detail-actions">
          <a v-if="article.source_url" :href="article.source_url" target="_blank" rel="noopener" class="btn-primary">查看原文 →</a>
          <button class="btn-ghost" @click="copyTitle">复制标题</button>
        </div>
      </div>

      <!-- 右栏：AI 解读 + 关联 -->
      <div class="detail-side">
        <div v-if="hasAiAnalysis" class="ai-card">
          <div class="ai-card-head">🤖 AI 解读</div>
          <div v-if="article.ai_keywords?.length" class="kw-row">
            <span v-for="kw in article.ai_keywords" :key="kw" class="kw-tag">{{ kw }}</span>
          </div>
          <span v-if="article.ai_sentiment" class="sentiment-badge" :class="'sentiment-' + article.ai_sentiment">
            {{ sentimentLabel(article.ai_sentiment) }}
          </span>
          <p v-if="article.ai_summary" class="ai-text">{{ article.ai_summary }}</p>
        </div>

        <div v-if="platformTop.length" class="side-card">
          <div class="side-card-head">💬 {{ article.platform_name }} 热榜</div>
          <ol class="side-list">
            <li v-for="(a, i) in platformTop" :key="a.id" class="side-row" @click="goArticle(a)">
              <span class="rank" :class="{ cur: a.id === article.id }">{{ i + 1 }}</span>
              <span class="title">{{ a.title }}</span>
              <span class="h">{{ fmtHeat(a.heat_score) }}</span>
            </li>
          </ol>
        </div>

        <div v-if="related.length" class="side-card">
          <div class="side-card-head">🔗 相关热点</div>
          <ol class="side-list">
            <li v-for="a in related" :key="a.id" class="side-row" @click="goArticle(a)">
              <span class="dot">·</span>
              <span class="title">{{ a.title }}</span>
            </li>
          </ol>
        </div>
      </div>
    </template>

    <div v-else class="not-found">文章不存在</div>
  </div>
</template>
```

- [ ] **Step 2: 重写脚本**

```vue
<script setup>
import { ref, computed, onMounted } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { getArticle, getRelated, getArticles } from '../api'
import LineChart from '../components/charts/LineChart.vue'

const route = useRoute()
const router = useRouter()
const article = ref(null)
const related = ref([])
const platformTop = ref([])
const loading = ref(true)
const copied = ref(false)

const hasAiAnalysis = computed(() =>
  article.value?.ai_keywords?.length ||
  article.value?.ai_sentiment ||
  article.value?.ai_summary
)
const trajectory = computed(() => article.value?.heat_trajectory || [])
const trajectoryData = computed(() =>
  trajectory.value.map(p => ({ date: (p.captured_at || '').slice(0, 10).slice(5), value: p.heat }))
)
const listedFor = computed(() => {
  const f = article.value?.first_seen_at
  if (!f) return ''
  const mins = Math.floor((Date.now() - new Date(f).getTime()) / 60000)
  if (mins < 60) return `${mins} 分钟`
  if (mins < 1440) return `${Math.floor(mins / 60)} 小时`
  return `${Math.floor(mins / 1440)} 天`
})

const trendClass = computed(() => {
  const t = trajectory.value
  if (t.length < 2) return 'flat'
  const first = t[0].heat
  const last = t[t.length - 1].heat
  if (last > first * 1.05) return 'up'
  if (last < first * 0.95) return 'down'
  return 'flat'
})
const trendText = computed(() => ({ up: '▲ 上升', down: '▼ 下降', flat: '— 平稳' })[trendClass.value])

function fmtHeat(h) {
  if (h == null) return '—'
  return h >= 10000 ? (h / 10000).toFixed(1) + '万' : String(h)
}
function fmtTime(s) {
  const d = new Date(s)
  const p = n => String(n).padStart(2, '0')
  return `${d.getFullYear()}-${p(d.getMonth() + 1)}-${p(d.getDate())} ${p(d.getHours())}:${p(d.getMinutes())}`
}
function sentimentLabel(s) {
  return ({ positive: '😊 正面', negative: '😟 负面', neutral: '😐 中性' })[s] || s
}
async function copyTitle() {
  try {
    await navigator.clipboard.writeText(article.value?.title || '')
    copied.value = true
    setTimeout(() => (copied.value = false), 1500)
  } catch { /* 忽略剪贴板权限失败 */ }
}
function goArticle(a) {
  router.push(`/article/${a.id}`)
}

onMounted(async () => {
  try {
    const id = route.params.id
    const [art, rel] = await Promise.all([
      getArticle(id),
      getRelated(id).catch(() => ({ results: [] })),
    ])
    article.value = art
    related.value = (rel.results || []).slice(0, 6)
    if (art.platform_slug) {
      const top = await getArticles({ platform: art.platform_slug, ordering: '-heat_score', page_size: 5 })
        .catch(() => ({ results: [] }))
      platformTop.value = top.results || []
    }
  } catch {
    article.value = null
  } finally {
    loading.value = false
  }
})
</script>
```

- [ ] **Step 3: 重写样式**（关键类）

```css
.detail-layout {
  display: flex;
  gap: 24px;
  align-items: flex-start;
  max-width: 1120px;
  margin: 0 auto;
}
.detail-main { flex: 1; min-width: 0; max-width: 760px; }
.detail-side { flex: 0 0 300px; }
.back-link { display: inline-block; margin-bottom: 16px; font-size: 13px; color: var(--text-secondary); }
.detail-header { display: flex; align-items: center; gap: 12px; margin-bottom: 14px; }
.platform-badge { color: #fff; font-size: 12px; padding: 3px 10px; border-radius: 10px; }
.heat { color: var(--color-heat); font-size: 14px; font-weight: 700; }
.detail-title { font-size: 24px; font-weight: 700; line-height: 1.4; color: var(--text-primary); margin-bottom: 10px; }
.detail-meta { font-size: 12px; color: var(--text-muted); padding-bottom: 14px; border-bottom: 1px solid var(--border-color); margin-bottom: 18px; }
.detail-summary { font-size: 15px; line-height: 2; color: #334155; margin-bottom: 22px; }
.trajectory-block { border: 1px solid var(--border-color); border-radius: 10px; padding: 12px 14px; margin-bottom: 18px; }
.trajectory-head { display: flex; align-items: center; gap: 8px; font-size: 13px; font-weight: 700; color: var(--text-primary); margin-bottom: 8px; }
.trajectory-trend { font-size: 11px; font-weight: 600; padding: 1px 8px; border-radius: 8px; }
.trajectory-trend.up { background: #fef2f2; color: #dc2626; }
.trajectory-trend.down { background: #eff6ff; color: #2563eb; }
.trajectory-trend.flat { background: var(--bg-primary); color: var(--text-muted); }
.detail-actions { display: flex; gap: 8px; }
.btn-primary { padding: 8px 18px; border-radius: 8px; background: #1e40af; color: #fff; font-size: 13px; }
.btn-ghost { padding: 8px 18px; border-radius: 8px; border: 1px solid var(--border-color); color: var(--text-secondary); font-size: 13px; }

.ai-card { background: #f5f3ff; border: 1px solid #ede9fe; border-radius: 10px; padding: 14px; margin-bottom: 12px; }
.ai-card-head { font-size: 13px; font-weight: 700; color: var(--text-primary); margin-bottom: 8px; }
.kw-row { display: flex; flex-wrap: wrap; gap: 4px; margin-bottom: 8px; }
.kw-tag { font-size: 10px; padding: 1px 8px; border-radius: 10px; background: #fff; border: 1px solid #ede9fe; color: #6d28d9; }
.sentiment-badge { display: inline-block; font-size: 12px; padding: 2px 10px; border-radius: 10px; font-weight: 600; margin-bottom: 8px; }
.sentiment-positive { background: #e8f5e9; color: #2e7d32; }
.sentiment-negative { background: #fce4ec; color: #c62828; }
.sentiment-neutral { background: #f5f5f5; color: #616161; }
.ai-text { font-size: 12.5px; line-height: 1.7; color: var(--text-secondary); }

.side-card { background: var(--bg-card); border: 1px solid var(--border-color); border-radius: 10px; padding: 12px; margin-bottom: 12px; }
.side-card-head { font-size: 13px; font-weight: 700; color: var(--text-primary); margin-bottom: 8px; }
.side-list { list-style: none; padding: 0; margin: 0; }
.side-row { display: flex; align-items: center; gap: 6px; padding: 5px 0; cursor: pointer; font-size: 12px; }
.side-row:hover .title { color: var(--color-accent); }
.rank { width: 16px; flex: none; font-weight: 700; color: var(--text-muted); }
.rank.cur { color: #dc2626; }
.dot { color: var(--text-muted); }
.title { flex: 1; color: var(--text-primary); white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
.h { color: var(--color-heat); font-size: 11px; font-weight: 600; }

@media (max-width: 900px) {
  .detail-layout { flex-direction: column; }
  .detail-side { flex: 1 1 auto; width: 100%; }
}
```

- [ ] **Step 4: 构建 + 浏览器目检**

Run: `cd frontend && npm run build`；浏览器打开一篇文章详情
Expected: 双栏；左主栏标题 24px、摘要 15px/行距 2、热度轨迹 ECharts 大图、查看原文/复制标题；右栏 AI 解读置顶 + 同平台热榜（当前篇高亮）+ 相关热点

- [ ] **Step 5: 提交**

```bash
git add frontend/src/views/DetailView.vue
git commit -m "feat(frontend): 详情页双栏重构 — 扩大摘要正文/热度轨迹ECharts大图/右栏AI解读置顶+同平台热榜+相关热点"
```

---

### Task 13: PlatformView 重构 + TrendSidebar 令牌化

**Files:**
- Modify: `frontend/src/views/PlatformView.vue`
- Modify: `frontend/src/components/TrendSidebar.vue`（令牌对齐 + 视觉统一为看板卡）

**Interfaces:**
- Consumes: `FeedCard / FeedGrid`（Task 9）、`TrendSidebar`
- Produces: 平台页 = FeedCard 列表 + 右栏平台级 AI 趋势卡；`.platform-layout` max-width 1600px

- [ ] **Step 1: PlatformView 结构调整**

模板 `main-col` 内将 `ArticleList / FeedGrid` 分支改为统一 `FeedGrid`（信息流列表），删除 `isRanked` 分支；`.platform-layout` max-width 改 `1600px`：

```css
.platform-layout {
  max-width: 1600px;
  margin: 0 auto;
  padding: 0 24px;
}
```

- [ ] **Step 2: TrendSidebar 令牌化**——把硬编码 `#2563eb`（border-bottom: 2px solid #7c3aed 保持 AI 紫）外的颜色替换为令牌；`sidebar-header` 下边框改 `var(--color-ai)`；卡片阴影改边框。无需改模板。

- [ ] **Step 3: 构建 + 浏览器目检**

Run: `cd frontend && npm run build`；浏览器打开 `/platform/weibo`
Expected: 单列 FeedCard 列表 + 右栏 AI 趋势卡；max-width 1600px

- [ ] **Step 4: 提交**

```bash
git add frontend/src/views/PlatformView.vue frontend/src/components/TrendSidebar.vue
git commit -m "refactor(frontend): 平台页对齐 — FeedCard列表 + max-width 1600px + TrendSidebar 令牌化"
```

---

## 阶段 E：收尾与验证

### Task 14: 其余页面对齐 + 品牌文案全量替换

**Files:**
- Modify: `frontend/src/views/NewsView.vue`（若有「热点总览/每日热点」文案替换）
- Modify: `frontend/src/views/CollectionView.vue`
- Modify: `frontend/src/components/PlatformTabs.vue`、`SettingsModal.vue` 等含旧品牌文案处

**Interfaces:**
- Produces: 全站品牌统一为「热点资讯/资讯总览」

- [ ] **Step 1: 全局替换旧文案**

Run: `grep -rn "每日热点\|热点总览\|热点浏览" frontend/src --include=*.vue --include=*.js`
Expected: 除本任务待改外无遗漏

对命中文件逐一替换为「热点资讯 / 资讯总览」。首页 `pageTitle`/`TITLES` 已在 Task 8 更新。

- [ ] **Step 2: NewsView / CollectionView 令牌一致性检查**（已用令牌则跳过；仅统一 `max-width` 与边框卡片风格）

- [ ] **Step 3: 构建校验**

Run: `cd frontend && npm run build`
Expected: 成功

- [ ] **Step 4: 提交**

```bash
git add -A frontend/src
git commit -m "refactor(frontend): 品牌文案全量替换为热点资讯/资讯总览 + 其余页面令牌一致性"
```

---

### Task 15: 全站浏览器冒烟 + 修复

**Files:**
- 视冒烟结果修复 `frontend/src/**`（本次不预期新增文件）

- [ ] **Step 1: 起服务**

Run: 后端 `.venv\Scripts\python.exe manage.py runserver 0.0.0.0:8000`（后台）+ 前端 `cd frontend && npm run dev -- --host 0.0.0.0 --port 5175`（后台）

- [ ] **Step 2: 逐页走查**（浏览器打开 http://localhost:5175）

- [ ] 首页：总览条（count-up/sparkline）、列表式信息流（缩略图+缺图占位）、今日要闻、各平台热榜宽网格、右栏 Bento 看板（趋势/情感/平台/词云渲染 + 滚动入场动画）、深色模式切换
- [ ] 详情页：双栏、标题/摘要尺度、热度轨迹图、右栏 AI 解读/同榜/相关；复制标题
- [ ] 平台页：FeedCard 列表 + 右栏 AI 趋势
- [ ] 要闻页 / 采集页 / AI 工作台：正常渲染，无回归
- [ ] 移动端断点（<900px）：侧栏抽屉、布局单列
- [ ] 无 console 报错

- [ ] **Step 3: 修复发现的问题并复验**

修复项各自 `npm run build` 确认无错。

- [ ] **Step 4: 全量后端回归**

Run: `.venv\Scripts\python.exe -X utf8 manage.py test myapp.tests`
Expected: 全部通过（后端无回归）

- [ ] **Step 5: 提交**

```bash
git add -A frontend/src
git commit -m "fix(frontend): 全站冒烟修复 — 按走查结果修复布局/动画/深色模式问题"
```

---

## Self-Review

**1. Spec 覆盖核对**（spec 每节 → 对应 Task）：
- §4 App Shell（侧栏168/顶栏tab/1600px）→ Task 8
- §5 首页（总览条增强/列表式缩略图/各平台网格/Bento右栏）→ Task 9,10,11
- §6 详情页双栏（扩大摘要/AI解读右栏/同榜/相关/热度轨迹大图）→ Task 12
- §7 平台页/要闻页/采集页 → Task 13,14
- §8 数据看板（Bento+ECharts）→ Task 7,11
- §9 FeedCard → Task 9
- §10 视觉令牌（琥珀/背景/SVG图标）→ Task 4,8
- §11 动画 → Task 6,7,11
- §12 后端（og:image/related/heat-history）→ Task 1,2,3
- §13 数据流 → Task 5,11,12
- §14 错误处理 → Task 1（og:image 失败不阻塞）、Task 9（图片 onerror）、Task 11,12（接口 catch）
- §15 测试 → Task 1,2,3（DRF 测试）+ Task 15（浏览器冒烟）
- §16 依赖 → Task 4

**2. 占位符扫描**：无 TBD/TODO；所有代码块给出完整实现；修改均标注具体文件/行。

**3. 类型一致性**：
- `getChartColors()` 字段 `text/axis/split/blue/cyan/amber/purple/palette` 在 Task 4 定义、Task 7 消费，一致
- `getHeatHistory`/`getRelated` 返回结构（Task 5）与后端（Task 2,3）一致
- `heatTrendData/sparkline/platformCompare/sentimentData/wordCloudWords`（Task 11）与各图表 props（Task 7）一致：`LineChart({data})`、`BarChart({categories,values})`、`DonutChart({data})`、`WordCloud({words})`
- `StatsStrip` props `{stats, sparkline}`（Task 10）与 HomeView 传入一致（Task 11）
- `FeedCard({article})`（Task 9）在 Home/Platform（Task 11,13）用法一致
