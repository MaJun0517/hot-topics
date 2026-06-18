# 每日热点聚合平台 — 实施计划

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 构建一个跨平台热点聚合网站，Django REST 后端 + Vue 3 前端，支持多平台 Tab 筛选、亮暗主题切换、AnySearch API 数据采集。

**Architecture:** 前后端分离 — Django 6.0 + DRF 提供 REST API（:8000），Vue 3 + Vite 提供 SPA 前端（:5173），通过 Axios + CORS 通信。平台和文章数据由 Django 管理命令通过 AnySearch API 定时拉取缓存到 SQLite。

**Tech Stack:** Python 3 + Django 6.0.6 + DRF + django-cors-headers, Vue 3 + Vite + Vue Router + Pinia + Axios

---

### Task 1: 安装后端依赖并配置 Django

**Files:**
- Create: `requirements.txt`
- Modify: `myproject/settings.py`

- [ ] **Step 1: 安装 DRF 和 CORS 依赖**

```bash
cd "c:\Users\Ma191\Desktop\项目2" && .venv/Scripts/pip install djangorestframework django-cors-headers
```

Expected: 成功安装两个包

- [ ] **Step 2: 写入 requirements.txt**

```bash
cd "c:\Users\Ma191\Desktop\项目2" && .venv/Scripts/pip freeze > requirements.txt
```

- [ ] **Step 3: 在 settings.py 的 INSTALLED_APPS 中添加 rest_framework 和 corsheaders**

在 [myproject/settings.py:33](myproject/settings.py#L33) 修改为：

```python
INSTALLED_APPS = [
    'simpleui',
    'django.contrib.admin',
    'django.contrib.auth',
    'django.contrib.contenttypes',
    'django.contrib.sessions',
    'django.contrib.messages',
    'django.contrib.staticfiles',
    'rest_framework',
    'corsheaders',
    'myapp',
]
```

- [ ] **Step 4: 在 MIDDLEWARE 中添加 corsheaders 中间件**

在 [myproject/settings.py:43](myproject/settings.py#L43) 修改，将 `CorsMiddleware` 放在 `CommonMiddleware` 之前：

```python
MIDDLEWARE = [
    'django.middleware.security.SecurityMiddleware',
    'django.contrib.sessions.middleware.SessionMiddleware',
    'corsheaders.middleware.CorsMiddleware',
    'django.middleware.common.CommonMiddleware',
    'django.middleware.csrf.CsrfViewMiddleware',
    'django.contrib.auth.middleware.AuthenticationMiddleware',
    'django.contrib.messages.middleware.MessageMiddleware',
    'django.middleware.clickjacking.XFrameOptionsMiddleware',
]
```

- [ ] **Step 5: 在 settings.py 末尾追加 CORS 和 DRF 配置**

```python
# CORS
CORS_ALLOWED_ORIGINS = [
    'http://localhost:5173',
    'http://127.0.0.1:5173',
]

# DRF
REST_FRAMEWORK = {
    'DEFAULT_PAGINATION_CLASS': 'rest_framework.pagination.PageNumberPagination',
    'PAGE_SIZE': 20,
    'DEFAULT_RENDERER_CLASSES': [
        'rest_framework.renderers.JSONRenderer',
    ],
}
```

- [ ] **Step 6: 验证 Django 服务正常启动**

```bash
cd "c:\Users\Ma191\Desktop\项目2" && timeout 5 .venv/Scripts/python manage.py check
```

Expected: `System check identified no issues (0 silenced).`

- [ ] **Step 7: Commit**

```bash
git add -A && git commit -m "chore: install DRF + CORS, configure settings"
```

---

### Task 2: 创建数据模型

**Files:**
- Modify: `myapp/models.py`

- [ ] **Step 1: 编写测试验证模型定义**

Create `myapp/tests/test_models.py`:

```python
from django.test import TestCase
from django.db.utils import IntegrityError
from myapp.models import Platform, HotArticle


class PlatformModelTest(TestCase):
    def test_create_platform(self):
        p = Platform.objects.create(
            name='抖音',
            slug='douyin',
            color='#e94560',
            icon='🎵',
            sort_order=1,
        )
        self.assertEqual(str(p), '抖音')
        self.assertEqual(p.slug, 'douyin')

    def test_slug_unique(self):
        Platform.objects.create(name='A', slug='test', color='#000', icon='X')
        with self.assertRaises(IntegrityError):
            Platform.objects.create(name='B', slug='test', color='#111', icon='Y')

    def test_is_active_default(self):
        p = Platform.objects.create(name='Test', slug='test2', color='#000', icon='T')
        self.assertTrue(p.is_active)


class HotArticleModelTest(TestCase):
    def setUp(self):
        self.platform = Platform.objects.create(
            name='抖音', slug='douyin', color='#e94560', icon='🎵'
        )

    def test_create_article(self):
        article = HotArticle.objects.create(
            title='测试热点标题',
            summary='这是一段测试摘要内容',
            source_url='https://example.com/article/1',
            platform=self.platform,
            heat_score=9800000,
            published_at='2026-06-18T10:00:00Z',
        )
        self.assertEqual(article.title, '测试热点标题')
        self.assertEqual(article.platform.slug, 'douyin')

    def test_ordering_by_heat_score(self):
        a1 = HotArticle.objects.create(
            title='Hot 1', summary='S1', source_url='https://x.com/1',
            platform=self.platform, heat_score=500,
            published_at='2026-06-18T10:00:00Z',
        )
        a2 = HotArticle.objects.create(
            title='Hot 2', summary='S2', source_url='https://x.com/2',
            platform=self.platform, heat_score=900,
            published_at='2026-06-18T10:00:00Z',
        )
        articles = list(HotArticle.objects.all())
        self.assertEqual(articles[0].heat_score, 900)
        self.assertEqual(articles[1].heat_score, 500)
```

- [ ] **Step 2: 运行测试确认失败**

```bash
cd "c:\Users\Ma191\Desktop\项目2" && .venv/Scripts/python manage.py test myapp.tests.test_models -v 2
```

Expected: FAIL — models 尚未定义

- [ ] **Step 3: 编写模型代码**

Replace `myapp/models.py`:

```python
from django.db import models


class Platform(models.Model):
    name = models.CharField(max_length=50, verbose_name='平台名称')
    slug = models.SlugField(unique=True, verbose_name='URL标识')
    color = models.CharField(max_length=7, default='#58a6ff', verbose_name='主题色')
    icon = models.CharField(max_length=10, default='📰', verbose_name='图标')
    sort_order = models.IntegerField(default=0, verbose_name='排序')
    is_active = models.BooleanField(default=True, verbose_name='启用')

    class Meta:
        ordering = ['sort_order', 'id']
        verbose_name = '平台'
        verbose_name_plural = '平台'

    def __str__(self):
        return self.name


class HotArticle(models.Model):
    title = models.CharField(max_length=200, verbose_name='标题')
    summary = models.TextField(verbose_name='摘要')
    source_url = models.URLField(verbose_name='原文链接')
    platform = models.ForeignKey(
        Platform, on_delete=models.CASCADE,
        related_name='articles', verbose_name='所属平台'
    )
    heat_score = models.IntegerField(default=0, verbose_name='热度值')
    cover_image = models.URLField(blank=True, null=True, verbose_name='封面图')
    published_at = models.DateTimeField(verbose_name='发布时间')
    created_at = models.DateTimeField(auto_now_add=True, verbose_name='入库时间')
    updated_at = models.DateTimeField(auto_now=True, verbose_name='更新时间')

    class Meta:
        ordering = ['-heat_score', '-created_at']
        indexes = [
            models.Index(fields=['platform', '-heat_score']),
        ]
        verbose_name = '热点文章'
        verbose_name_plural = '热点文章'

    def __str__(self):
        return self.title[:50]
```

- [ ] **Step 4: 运行迁移**

```bash
cd "c:\Users\Ma191\Desktop\项目2" && .venv/Scripts/python manage.py makemigrations myapp && .venv/Scripts/python manage.py migrate
```

Expected: `Creating tables for myapp... OK`

- [ ] **Step 5: 运行测试确认通过**

```bash
cd "c:\Users\Ma191\Desktop\项目2" && .venv/Scripts/python manage.py test myapp.tests.test_models -v 2
```

Expected: all 4 tests PASS

- [ ] **Step 6: Commit**

```bash
git add -A && git commit -m "feat: add Platform and HotArticle models"
```

---

### Task 3: 创建 DRF 序列化器与 API 视图

**Files:**
- Create: `myapp/serializers.py`
- Modify: `myapp/views.py`
- Create: `myapp/urls.py`
- Modify: `myproject/urls.py`

- [ ] **Step 1: 编写 API 测试**

Create `myapp/tests/test_api.py`:

```python
from django.test import TestCase
from django.urls import reverse
from rest_framework.test import APIClient
from rest_framework import status
from myapp.models import Platform, HotArticle


class PlatformAPITest(TestCase):
    def setUp(self):
        self.client = APIClient()
        self.p1 = Platform.objects.create(
            name='抖音', slug='douyin', color='#e94560', icon='🎵', sort_order=1
        )
        self.p2 = Platform.objects.create(
            name='小红书', slug='xiaohongshu', color='#f778ba', icon='📕', sort_order=2
        )
        Platform.objects.create(
            name='禁用平台', slug='disabled', color='#000', icon='X', is_active=False
        )

    def test_list_platforms(self):
        url = reverse('platform-list')
        response = self.client.get(url)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(len(response.data['results']), 3)

    def test_list_active_platforms(self):
        url = reverse('platform-list') + '?is_active=true'
        response = self.client.get(url)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(len(response.data['results']), 2)


class ArticleAPITest(TestCase):
    def setUp(self):
        self.client = APIClient()
        self.p1 = Platform.objects.create(
            name='抖音', slug='douyin', color='#e94560', icon='🎵'
        )
        self.p2 = Platform.objects.create(
            name='油管', slug='youtube', color='#ff7b72', icon='▶️'
        )
        self.a1 = HotArticle.objects.create(
            title='抖音热点', summary='摘要1', source_url='https://x.com/1',
            platform=self.p1, heat_score=900,
            published_at='2026-06-18T10:00:00Z',
        )
        self.a2 = HotArticle.objects.create(
            title='油管热点', summary='摘要2', source_url='https://x.com/2',
            platform=self.p2, heat_score=800,
            published_at='2026-06-18T09:00:00Z',
        )

    def test_list_articles(self):
        url = reverse('article-list')
        response = self.client.get(url)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(len(response.data['results']), 2)

    def test_filter_by_platform(self):
        url = reverse('article-list') + '?platform=douyin'
        response = self.client.get(url)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(len(response.data['results']), 1)
        self.assertEqual(response.data['results'][0]['title'], '抖音热点')

    def test_search_articles(self):
        url = reverse('article-list') + '?q=油管'
        response = self.client.get(url)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(len(response.data['results']), 1)
        self.assertEqual(response.data['results'][0]['platform_name'], '油管')

    def test_article_detail(self):
        url = reverse('article-detail', kwargs={'pk': self.a1.pk})
        response = self.client.get(url)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data['title'], '抖音热点')
        self.assertIn('platform_name', response.data)
```

- [ ] **Step 2: 运行测试确认失败**

```bash
cd "c:\Users\Ma191\Desktop\项目2" && .venv/Scripts/python manage.py test myapp.tests.test_api -v 2
```

Expected: FAIL — serializers 和 views 尚未创建

- [ ] **Step 3: 创建序列化器**

Create `myapp/serializers.py`:

```python
from rest_framework import serializers
from myapp.models import Platform, HotArticle


class PlatformSerializer(serializers.ModelSerializer):
    class Meta:
        model = Platform
        fields = ['id', 'name', 'slug', 'color', 'icon', 'sort_order', 'is_active']


class HotArticleListSerializer(serializers.ModelSerializer):
    platform_name = serializers.CharField(source='platform.name', read_only=True)
    platform_slug = serializers.CharField(source='platform.slug', read_only=True)
    platform_color = serializers.CharField(source='platform.color', read_only=True)
    platform_icon = serializers.CharField(source='platform.icon', read_only=True)

    class Meta:
        model = HotArticle
        fields = [
            'id', 'title', 'summary', 'source_url',
            'platform', 'platform_name', 'platform_slug',
            'platform_color', 'platform_icon',
            'heat_score', 'cover_image', 'published_at', 'created_at',
        ]


class HotArticleDetailSerializer(HotArticleListSerializer):
    class Meta(HotArticleListSerializer.Meta):
        pass
```

- [ ] **Step 4: 创建 API 视图**

Replace `myapp/views.py`:

```python
from rest_framework import viewsets, filters
from rest_framework.response import Response
from django_filters.rest_framework import DjangoFilterBackend
from myapp.models import Platform, HotArticle
from myapp.serializers import (
    PlatformSerializer,
    HotArticleListSerializer,
    HotArticleDetailSerializer,
)


class PlatformViewSet(viewsets.ReadOnlyModelViewSet):
    queryset = Platform.objects.all()
    serializer_class = PlatformSerializer
    filterset_fields = ['is_active']


class ArticleViewSet(viewsets.ReadOnlyModelViewSet):
    queryset = HotArticle.objects.select_related('platform').all()
    filter_backends = [DjangoFilterBackend, filters.SearchFilter, filters.OrderingFilter]
    filterset_fields = ['platform__slug']
    search_fields = ['title', 'summary']
    ordering_fields = ['heat_score', 'published_at', 'created_at']
    ordering = ['-heat_score']

    def get_serializer_class(self):
        if self.action == 'list':
            return HotArticleListSerializer
        return HotArticleDetailSerializer
```

- [ ] **Step 5: 创建应用 URL 路由**

Create `myapp/urls.py`:

```python
from django.urls import path, include
from rest_framework.routers import DefaultRouter
from myapp.views import PlatformViewSet, ArticleViewSet

router = DefaultRouter()
router.register(r'platforms', PlatformViewSet, basename='platform')
router.register(r'articles', ArticleViewSet, basename='article')

urlpatterns = [
    path('', include(router.urls)),
]
```

- [ ] **Step 6: 在项目 URL 中挂载 API 路由**

Replace `myproject/urls.py`:

```python
from django.contrib import admin
from django.urls import path, include

urlpatterns = [
    path('admin/', admin.site.urls),
    path('api/', include('myapp.urls')),
]
```

- [ ] **Step 7: 安装 django-filter 并运行测试**

```bash
cd "c:\Users\Ma191\Desktop\项目2" && .venv/Scripts/pip install django-filter
```

Then run tests:

```bash
cd "c:\Users\Ma191\Desktop\项目2" && .venv/Scripts/python manage.py test myapp.tests.test_api -v 2
```

Expected: all 6 tests PASS

- [ ] **Step 8: 手动验证 API 可用**

先确保 Django 在运行（重新启动可解决旧进程问题）。然后:

```bash
curl -s http://127.0.0.1:8000/api/platforms/ | python -m json.tool
```

Expected: 返回空列表 `[]` 或已有平台数据

- [ ] **Step 9: Commit**

```bash
git add -A && git commit -m "feat: add DRF serializers, views, and API routing"
```

---

### Task 4: 注册后台管理并录入初始数据

**Files:**
- Modify: `myapp/admin.py`

- [ ] **Step 1: 注册模型到管理后台**

Replace `myapp/admin.py`:

```python
from django.contrib import admin
from myapp.models import Platform, HotArticle


@admin.register(Platform)
class PlatformAdmin(admin.ModelAdmin):
    list_display = ['name', 'slug', 'color', 'icon', 'sort_order', 'is_active']
    list_editable = ['sort_order', 'is_active']
    prepopulated_fields = {'slug': ('name',)}


@admin.register(HotArticle)
class HotArticleAdmin(admin.ModelAdmin):
    list_display = ['title', 'platform', 'heat_score', 'published_at', 'created_at']
    list_filter = ['platform']
    search_fields = ['title', 'summary']
    ordering = ['-heat_score']
```

- [ ] **Step 2: 访问后台确认模型可见**

打开浏览器访问 http://127.0.0.1:8000/admin/ ，用 MaJun0517 / 0410 登录。

Expected: 左侧导航出现"平台"和"热点文章"两个模型

- [ ] **Step 3: 通过后台添加初始平台数据**

在后台依次添加以下平台：
- 抖音 / douyin / #e94560 / 🎵
- 小红书 / xiaohongshu / #f778ba / 📕
- 油管 / youtube / #ff7b72 / ▶️
- 新闻 / news / #58a6ff / 📰

- [ ] **Step 4: 验证 API 返回平台数据**

```bash
curl -s http://127.0.0.1:8000/api/platforms/
```

Expected: 返回 4 个平台的 JSON 数组

- [ ] **Step 5: Commit**

```bash
git add -A && git commit -m "feat: register models in admin, seed platforms"
```

---

### Task 5: 创建 AnySearch 热点拉取命令

**Files:**
- Create: `myapp/management/__init__.py`
- Create: `myapp/management/commands/__init__.py`
- Create: `myapp/management/commands/fetch_hot.py`

- [ ] **Step 1: 创建空 __init__.py 文件**

```bash
touch "c:\Users\Ma191\Desktop\项目2\myapp\management\__init__.py"
touch "c:\Users\Ma191\Desktop\项目2\myapp\management\commands\__init__.py"
```

- [ ] **Step 2: 创建管理命令**

Create `myapp/management/commands/fetch_hot.py`:

```python
from django.core.management.base import BaseCommand
from django.utils import timezone
from myapp.models import Platform, HotArticle


class Command(BaseCommand):
    help = '通过 AnySearch API 拉取各平台热点数据'

    def add_arguments(self, parser):
        parser.add_argument(
            '--platform', type=str, default=None,
            help='指定平台 slug（不指定则拉取全部）'
        )

    def handle(self, *args, **options):
        platform_slug = options['platform']
        if platform_slug:
            platforms = Platform.objects.filter(slug=platform_slug, is_active=True)
        else:
            platforms = Platform.objects.filter(is_active=True)

        if not platforms.exists():
            self.stdout.write(self.style.WARNING('没有可用的平台'))
            return

        total_created = 0
        total_updated = 0

        for platform in platforms:
            self.stdout.write(f'正在拉取 [{platform.name}] 的热点...')
            created, updated = self._fetch_for_platform(platform)
            total_created += created
            total_updated += updated
            self.stdout.write(
                f'  [{platform.name}] 新增 {created} 条，更新 {updated} 条'
            )

        self.stdout.write(self.style.SUCCESS(
            f'完成! 共新增 {total_created} 条，更新 {total_updated} 条热点'
        ))

    def _fetch_for_platform(self, platform):
        import subprocess
        import json
        from pathlib import Path

        skill_dir = Path.home() / '.claude' / 'skills' / 'anysearch'
        cli_script = skill_dir / 'scripts' / 'anysearch_cli.py'

        query = f'{platform.name} 今日热点'

        try:
            result = subprocess.run(
                ['python', str(cli_script), 'search', query, '--max_results', '10'],
                capture_output=True, text=True, timeout=30,
            )
            if result.returncode != 0:
                self.stdout.write(self.style.ERROR(
                    f'  AnySearch 调用失败: {result.stderr[:200]}'
                ))
                return 0, 0

            data = json.loads(result.stdout)
        except FileNotFoundError:
            self.stdout.write(self.style.ERROR(
                f'  AnySearch CLI 未找到: {cli_script}'
            ))
            return 0, 0
        except subprocess.TimeoutExpired:
            self.stdout.write(self.style.ERROR(f'  AnySearch 调用超时'))
            return 0, 0
        except json.JSONDecodeError:
            self.stdout.write(self.style.ERROR(
                f'  AnySearch 返回非 JSON: {result.stdout[:200]}'
            ))
            return 0, 0

        results = data.get('results', []) if isinstance(data, dict) else []

        created = 0
        updated = 0
        now = timezone.now()

        for item in results:
            url = item.get('url', '')
            if not url:
                continue

            title = item.get('title', '')[:200]
            snippet = item.get('snippet', '') or item.get('description', '')

            article, is_new = HotArticle.objects.update_or_create(
                source_url=url,
                defaults={
                    'title': title,
                    'summary': snippet,
                    'platform': platform,
                    'heat_score': item.get('rank_score', 0) or 0,
                    'published_at': item.get('published_at') or now,
                },
            )
            if is_new:
                created += 1
            else:
                updated += 1

        return created, updated
```

- [ ] **Step 3: 运行测试确认命令逻辑正确**

```bash
cd "c:\Users\Ma191\Desktop\项目2" && .venv/Scripts/python manage.py test myapp -v 2
```

Expected: 之前的所有测试仍然 PASS

- [ ] **Step 4: 手动测试拉取命令**

```bash
cd "c:\Users\Ma191\Desktop\项目2" && .venv/Scripts/python manage.py fetch_hot --platform douyin
```

Expected: 调用 AnySearch 拉取抖音热点，输出新增/更新条数

- [ ] **Step 5: Commit**

```bash
git add -A && git commit -m "feat: add fetch_hot management command with AnySearch integration"
```

---

### Task 6: 创建 Vue 3 + Vite 前端项目

**Files:**
- Create: `frontend/` (整个 Vite 项目)

- [ ] **Step 1: 使用 Vite 脚手架创建 Vue 项目**

```bash
cd "c:\Users\Ma191\Desktop\项目2" && npm create vite@latest frontend -- --template vue
```

When prompted, confirm to proceed.

- [ ] **Step 2: 安装 Vue 生态依赖**

```bash
cd "c:\Users\Ma191\Desktop\项目2\frontend" && npm install && npm install vue-router@4 pinia axios
```

Expected: 所有包安装成功

- [ ] **Step 3: 配置 Vite 代理**

Replace `frontend/vite.config.js`:

```js
import { defineConfig } from 'vite'
import vue from '@vitejs/plugin-vue'

export default defineConfig({
  plugins: [vue()],
  server: {
    port: 5173,
    proxy: {
      '/api': {
        target: 'http://127.0.0.1:8000',
        changeOrigin: true,
      },
    },
  },
})
```

- [ ] **Step 4: 启动 Vite 开发服务器验证**

```bash
cd "c:\Users\Ma191\Desktop\项目2\frontend" && npx vite --host &
sleep 3 && curl -s -o /dev/null -w "%{http_code}" http://localhost:5173
```

Expected: 返回 200

- [ ] **Step 5: Commit**

```bash
git add -A && git commit -m "feat: scaffold Vue 3 + Vite frontend project"
```

---

### Task 7: 创建 CSS 主题变量与全局样式

**Files:**
- Create: `frontend/src/assets/styles/variables.css`
- Create: `frontend/src/assets/styles/global.css`

- [ ] **Step 1: 创建 CSS 变量文件**

Create `frontend/src/assets/styles/variables.css`:

```css
/* 亮色主题（默认） */
:root {
  --bg-primary: #f8f9fa;
  --bg-secondary: #ffffff;
  --bg-card: #ffffff;
  --bg-card-hover: #f0f0f5;
  --bg-header: #ffffff;
  --bg-footer: #1a1a2e;
  --text-primary: #1a1a2e;
  --text-secondary: #666666;
  --text-muted: #999999;
  --border-color: #e0e0e0;
  --shadow-card: 0 1px 4px rgba(0, 0, 0, 0.06);
  --shadow-card-hover: 0 4px 16px rgba(0, 0, 0, 0.12);
  --tab-active-bg: #1a1a2e;
  --tab-active-text: #ffffff;
  --tab-inactive-bg: #ffffff;
  --tab-inactive-text: #666666;
  --tab-inactive-border: #e0e0e0;
  --header-shadow: 0 1px 3px rgba(0, 0, 0, 0.06);
  --radius-card: 12px;
  --radius-tab: 20px;
  --transition: 0.2s ease;
}

/* 暗色主题 */
[data-theme="dark"] {
  --bg-primary: #0f0f1a;
  --bg-secondary: #0f0f1a;
  --bg-card: #1a1a2e;
  --bg-card-hover: #22223a;
  --bg-header: #1a1a2e;
  --bg-footer: #0a0a14;
  --text-primary: #e0e0e0;
  --text-secondary: #999999;
  --text-muted: #666666;
  --border-color: #2a2a3e;
  --shadow-card: 0 1px 4px rgba(0, 0, 0, 0.3);
  --shadow-card-hover: 0 4px 16px rgba(0, 0, 0, 0.5);
  --tab-active-bg: #e94560;
  --tab-active-text: #ffffff;
  --tab-inactive-bg: transparent;
  --tab-inactive-text: #888888;
  --tab-inactive-border: transparent;
  --header-shadow: 0 1px 3px rgba(0, 0, 0, 0.4);
}
```

- [ ] **Step 2: 创建全局样式**

Create `frontend/src/assets/styles/global.css`:

```css
@import './variables.css';

* {
  margin: 0;
  padding: 0;
  box-sizing: border-box;
}

body {
  font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto,
    'Helvetica Neue', Arial, sans-serif;
  background-color: var(--bg-primary);
  color: var(--text-primary);
  transition: background-color var(--transition), color var(--transition);
}

#app {
  min-height: 100vh;
  display: flex;
  flex-direction: column;
}

a {
  color: inherit;
  text-decoration: none;
}

button {
  cursor: pointer;
  border: none;
  background: none;
  font: inherit;
  color: inherit;
}

img {
  max-width: 100%;
}

.container {
  max-width: 1200px;
  margin: 0 auto;
  padding: 0 20px;
  width: 100%;
}

.page {
  flex: 1;
  padding: 24px 0;
}
```

- [ ] **Step 3: Commit**

```bash
git add -A && git commit -m "feat: add CSS theme variables and global styles"
```

---

### Task 8: 创建 Pinia 主题状态管理

**Files:**
- Create: `frontend/src/stores/theme.js`

- [ ] **Step 1: 创建主题 Store**

Create `frontend/src/stores/theme.js`:

```js
import { defineStore } from 'pinia'
import { ref, watch } from 'vue'

export const useThemeStore = defineStore('theme', () => {
  const saved = localStorage.getItem('theme') || 'light'
  const theme = ref(saved)

  function setTheme(mode) {
    theme.value = mode
    localStorage.setItem('theme', mode)
    applyTheme(mode)
  }

  function toggleTheme() {
    setTheme(theme.value === 'light' ? 'dark' : 'light')
  }

  function applyTheme(mode) {
    if (mode === 'dark') {
      document.documentElement.setAttribute('data-theme', 'dark')
    } else {
      document.documentElement.removeAttribute('data-theme')
    }
  }

  // 初始化时应用
  applyTheme(theme.value)

  return { theme, setTheme, toggleTheme }
})
```

- [ ] **Step 2: Commit**

```bash
git add -A && git commit -m "feat: add Pinia theme store with localStorage persistence"
```

---

### Task 9: 创建 Axios API 服务层

**Files:**
- Create: `frontend/src/api/index.js`

- [ ] **Step 1: 创建 API 封装**

Create `frontend/src/api/index.js`:

```js
import axios from 'axios'

const api = axios.create({
  baseURL: '/api',
  timeout: 10000,
})

export function getPlatforms() {
  return api.get('/platforms/').then(r => r.data.results)
}

export function getArticles(params = {}) {
  const query = {}
  if (params.platform) query.platform = params.platform
  if (params.q) query.q = params.q
  if (params.page) query.page = params.page
  if (params.ordering) query.ordering = params.ordering
  return api.get('/articles/', { params: query }).then(r => r.data)
}

export function getArticle(id) {
  return api.get(`/articles/${id}/`).then(r => r.data)
}

export default api
```

- [ ] **Step 2: Commit**

```bash
git add -A && git commit -m "feat: add Axios API service layer"
```

---

### Task 10: 创建 Vue Router

**Files:**
- Create: `frontend/src/router/index.js`
- Modify: `frontend/src/main.js`

- [ ] **Step 1: 创建路由配置**

Create `frontend/src/router/index.js`:

```js
import { createRouter, createWebHistory } from 'vue-router'

const routes = [
  {
    path: '/',
    name: 'home',
    component: () => import('../views/HomeView.vue'),
  },
  {
    path: '/article/:id',
    name: 'article-detail',
    component: () => import('../views/DetailView.vue'),
  },
  {
    path: '/about',
    name: 'about',
    component: () => import('../views/AboutView.vue'),
  },
  {
    path: '/contact',
    name: 'contact',
    component: () => import('../views/ContactView.vue'),
  },
]

const router = createRouter({
  history: createWebHistory(),
  routes,
})

export default router
```

- [ ] **Step 2: 更新 main.js**

Replace `frontend/src/main.js`:

```js
import { createApp } from 'vue'
import { createPinia } from 'pinia'
import App from './App.vue'
import router from './router'
import './assets/styles/global.css'

const app = createApp(App)
app.use(createPinia())
app.use(router)
app.mount('#app')
```

- [ ] **Step 3: Commit**

```bash
git add -A && git commit -m "feat: configure Vue Router and main.js entry"
```

---

### Task 11: 创建 App.vue 布局壳

**Files:**
- Replace: `frontend/src/App.vue`

- [ ] **Step 1: 编写 App.vue**

Replace `frontend/src/App.vue`:

```vue
<template>
  <AppHeader />
  <main class="page">
    <router-view />
  </main>
  <AppFooter />
</template>

<script setup>
import AppHeader from './components/AppHeader.vue'
import AppFooter from './components/AppFooter.vue'
</script>
```

- [ ] **Step 2: Commit**

```bash
git add -A && git commit -m "feat: create App.vue layout shell"
```

---

### Task 12: 创建 AppHeader 组件

**Files:**
- Create: `frontend/src/components/AppHeader.vue`

- [ ] **Step 1: 创建顶栏组件**

Create `frontend/src/components/AppHeader.vue`:

```vue
<template>
  <header class="app-header" :style="{ background: headerBg, boxShadow: headerShadow }">
    <div class="container header-inner">
      <router-link to="/" class="logo">🔥 每日热点</router-link>
      <nav class="nav-links">
        <router-link to="/" class="nav-link">首页</router-link>
        <router-link to="/about" class="nav-link">关于</router-link>
        <router-link to="/contact" class="nav-link">联系</router-link>
      </nav>
      <button class="theme-toggle" @click="theme.toggleTheme()">
        {{ theme.theme === 'light' ? '🌙' : '☀️' }}
      </button>
    </div>
  </header>
</template>

<script setup>
import { useThemeStore } from '../stores/theme'
const theme = useThemeStore()
const headerBg = 'var(--bg-header)'
const headerShadow = 'var(--header-shadow)'
</script>

<style scoped>
.app-header {
  position: sticky;
  top: 0;
  z-index: 100;
  padding: 14px 0;
  transition: background var(--transition), box-shadow var(--transition);
}
.header-inner {
  display: flex;
  align-items: center;
  justify-content: space-between;
}
.logo {
  font-size: 20px;
  font-weight: 700;
  color: var(--text-primary);
}
.nav-links {
  display: flex;
  gap: 24px;
}
.nav-link {
  font-size: 14px;
  color: var(--text-secondary);
  transition: color 0.2s;
  padding: 4px 0;
}
.nav-link:hover,
.nav-link.router-link-active {
  color: var(--text-primary);
}
.theme-toggle {
  font-size: 18px;
  padding: 4px 10px;
  border-radius: 14px;
  background: var(--bg-card);
  transition: background 0.2s;
}
.theme-toggle:hover {
  background: var(--bg-card-hover);
}
</style>
```

- [ ] **Step 2: Commit**

```bash
git add -A && git commit -m "feat: create AppHeader with navigation and theme toggle"
```

---

### Task 13: 创建 AppFooter 组件

**Files:**
- Create: `frontend/src/components/AppFooter.vue`

- [ ] **Step 1: 创建底栏组件**

Create `frontend/src/components/AppFooter.vue`:

```vue
<template>
  <footer class="app-footer">
    <div class="container footer-inner">
      <p class="footer-text">🔥 每日热点 — 聚合全网热点，一页掌握趋势</p>
      <p class="footer-copy">© 2026 HotTopics. All rights reserved.</p>
    </div>
  </footer>
</template>

<script setup>
</script>

<style scoped>
.app-footer {
  background: var(--bg-footer);
  padding: 32px 0;
  margin-top: auto;
}
.footer-inner {
  text-align: center;
}
.footer-text {
  color: #aaa;
  font-size: 14px;
  margin-bottom: 8px;
}
.footer-copy {
  color: #666;
  font-size: 12px;
}
</style>
```

- [ ] **Step 2: Commit**

```bash
git add -A && git commit -m "feat: create AppFooter component"
```

---

### Task 14: 创建 PlatformTabs 组件

**Files:**
- Create: `frontend/src/components/PlatformTabs.vue`

- [ ] **Step 1: 创建平台 Tab 组件**

Create `frontend/src/components/PlatformTabs.vue`:

```vue
<template>
  <div class="platform-tabs">
    <button
      v-for="tab in tabs"
      :key="tab.slug"
      :class="['tab', { active: activeSlug === tab.slug }]"
      :style="tabStyle(tab)"
      @click="$emit('select', tab.slug)"
    >
      {{ tab.icon }} {{ tab.name }}
    </button>
  </div>
</template>

<script setup>
const props = defineProps({
  platforms: { type: Array, required: true },
  activeSlug: { type: String, default: '' },
})
defineEmits(['select'])

const tabs = [
  { slug: '', name: '全部', icon: '', color: '#1a1a2e' },
  ...props.platforms,
]

function tabStyle(tab) {
  if (props.activeSlug === tab.slug) {
    const bg = tab.slug ? tab.color : 'var(--tab-active-bg)'
    return { background: bg, color: '#fff', borderColor: bg }
  }
  return {
    background: 'var(--tab-inactive-bg)',
    color: 'var(--tab-inactive-text)',
    borderColor: 'var(--tab-inactive-border)',
  }
}
</script>

<style scoped>
.platform-tabs {
  display: flex;
  flex-wrap: wrap;
  gap: 8px;
  margin-bottom: 20px;
}
.tab {
  padding: 6px 16px;
  border-radius: var(--radius-tab);
  font-size: 13px;
  font-weight: 500;
  border: 1px solid transparent;
  transition: all var(--transition);
}
.tab:hover:not(.active) {
  border-color: var(--border-color);
}
</style>
```

- [ ] **Step 2: Commit**

```bash
git add -A && git commit -m "feat: create PlatformTabs component"
```

---

### Task 15: 创建 ArticleCard 组件

**Files:**
- Create: `frontend/src/components/ArticleCard.vue`

- [ ] **Step 1: 创建文章卡片组件**

Create `frontend/src/components/ArticleCard.vue`:

```vue
<template>
  <article
    class="article-card"
    :style="cardStyle"
    @mouseenter="hover = true"
    @mouseleave="hover = false"
  >
    <div class="card-top-bar" :style="{ background: article.platform_color }"></div>
    <div class="card-body">
      <div class="card-meta">
        <span class="platform-badge" :style="{ background: article.platform_color }">
          {{ article.platform_icon }} {{ article.platform_name }}
        </span>
        <span class="heat-score" :style="{ color: article.platform_color }">
          🔥 {{ formatHeat(article.heat_score) }}热度
        </span>
      </div>
      <h3 class="card-title">
        <router-link :to="`/article/${article.id}`">
          {{ article.title }}
        </router-link>
      </h3>
      <p class="card-summary">{{ article.summary }}</p>
      <time class="card-time">{{ formatTime(article.published_at) }}</time>
    </div>
  </article>
</template>

<script setup>
import { ref, computed } from 'vue'

const props = defineProps({
  article: { type: Object, required: true },
})

const hover = ref(false)

const cardStyle = computed(() => ({
  borderTopColor: props.article.platform_color,
  boxShadow: hover.value
    ? 'var(--shadow-card-hover)'
    : 'var(--shadow-card)',
}))

function formatHeat(score) {
  if (score >= 10000) return (score / 10000).toFixed(0) + '万'
  return score.toString()
}

function formatTime(dateStr) {
  const date = new Date(dateStr)
  const now = new Date()
  const diff = now - date
  const minutes = Math.floor(diff / 60000)
  if (minutes < 60) return `${minutes}分钟前`
  const hours = Math.floor(minutes / 60)
  if (hours < 24) return `${hours}小时前`
  return date.toLocaleDateString('zh-CN')
}
</script>

<style scoped>
.article-card {
  background: var(--bg-card);
  border-radius: var(--radius-card);
  overflow: hidden;
  border-top: 3px solid;
  transition: box-shadow var(--transition), transform var(--transition);
}
.article-card:hover {
  transform: translateY(-2px);
}
.card-top-bar {
  height: 3px;
  margin-top: -3px;
}
.card-body {
  padding: 14px;
}
.card-meta {
  display: flex;
  align-items: center;
  gap: 8px;
  margin-bottom: 8px;
}
.platform-badge {
  color: #fff;
  font-size: 11px;
  padding: 2px 8px;
  border-radius: 10px;
}
.heat-score {
  font-size: 12px;
  font-weight: 600;
}
.card-title {
  font-size: 15px;
  font-weight: 700;
  line-height: 1.4;
  margin-bottom: 6px;
  color: var(--text-primary);
}
.card-title a:hover {
  text-decoration: underline;
}
.card-summary {
  font-size: 12px;
  color: var(--text-muted);
  line-height: 1.5;
  display: -webkit-box;
  -webkit-line-clamp: 2;
  -webkit-box-orient: vertical;
  overflow: hidden;
  margin-bottom: 8px;
}
.card-time {
  font-size: 11px;
  color: var(--text-muted);
}
</style>
```

- [ ] **Step 2: Commit**

```bash
git add -A && git commit -m "feat: create ArticleCard component"
```

---

### Task 16: 创建 ArticleList 组件

**Files:**
- Create: `frontend/src/components/ArticleList.vue`

- [ ] **Step 1: 创建文章列表组件**

Create `frontend/src/components/ArticleList.vue`:

```vue
<template>
  <div class="article-list">
    <div v-if="articles.length === 0" class="empty">
      暂无热点数据
    </div>
    <div v-else class="card-grid">
      <ArticleCard
        v-for="article in articles"
        :key="article.id"
        :article="article"
      />
    </div>
  </div>
</template>

<script setup>
import ArticleCard from './ArticleCard.vue'

defineProps({
  articles: { type: Array, required: true },
})
</script>

<style scoped>
.card-grid {
  display: grid;
  grid-template-columns: repeat(2, 1fr);
  gap: 14px;
}
@media (max-width: 768px) {
  .card-grid {
    grid-template-columns: 1fr;
  }
}
.empty {
  text-align: center;
  padding: 60px 0;
  color: var(--text-muted);
  font-size: 15px;
}
</style>
```

- [ ] **Step 2: Commit**

```bash
git add -A && git commit -m "feat: create ArticleList grid component"
```

---

### Task 17: 创建 HomeView 首页

**Files:**
- Create: `frontend/src/views/HomeView.vue`

- [ ] **Step 1: 创建首页视图**

Create `frontend/src/views/HomeView.vue`:

```vue
<template>
  <div class="container">
    <PlatformTabs
      :platforms="platforms"
      :activeSlug="activePlatform"
      @select="onPlatformChange"
    />
    <ArticleList :articles="articles" />
    <div v-if="loading" class="loading">加载中...</div>
  </div>
</template>

<script setup>
import { ref, onMounted } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { getPlatforms, getArticles } from '../api'
import PlatformTabs from '../components/PlatformTabs.vue'
import ArticleList from '../components/ArticleList.vue'

const route = useRoute()
const router = useRouter()

const platforms = ref([])
const articles = ref([])
const activePlatform = ref(route.query.platform || '')
const loading = ref(false)

onMounted(async () => {
  platforms.value = await getPlatforms()
  await fetchArticles()
})

async function fetchArticles() {
  loading.value = true
  try {
    const params = {}
    if (activePlatform.value) params.platform = activePlatform.value
    const data = await getArticles(params)
    articles.value = data.results || []
  } finally {
    loading.value = false
  }
}

function onPlatformChange(slug) {
  activePlatform.value = slug
  router.replace({ query: slug ? { platform: slug } : {} })
  fetchArticles()
}
</script>

<style scoped>
.loading {
  text-align: center;
  padding: 40px;
  color: var(--text-muted);
}
</style>
```

- [ ] **Step 2: Commit**

```bash
git add -A && git commit -m "feat: create HomeView with platform tabs and article list"
```

---

### Task 18: 创建 DetailView 详情页

**Files:**
- Create: `frontend/src/views/DetailView.vue`

- [ ] **Step 1: 创建详情页视图**

Create `frontend/src/views/DetailView.vue`:

```vue
<template>
  <div class="container detail-page">
    <div v-if="loading" class="loading">加载中...</div>
    <template v-else-if="article">
      <router-link to="/" class="back-link">← 返回首页</router-link>
      <article class="detail-card">
        <div class="detail-header">
          <span class="platform-badge" :style="{ background: article.platform_color }">
            {{ article.platform_icon }} {{ article.platform_name }}
          </span>
          <span class="heat" :style="{ color: article.platform_color }">
            🔥 {{ article.heat_score >= 10000 ? (article.heat_score / 10000).toFixed(0) + '万' : article.heat_score }}热度
          </span>
        </div>
        <h1 class="detail-title">{{ article.title }}</h1>
        <time class="detail-time">{{ new Date(article.published_at).toLocaleString('zh-CN') }}</time>
        <div class="detail-summary">{{ article.summary }}</div>
        <a
          v-if="article.source_url"
          :href="article.source_url"
          target="_blank"
          rel="noopener"
          class="source-link"
        >
          查看原文 →
        </a>
      </article>
    </template>
    <div v-else class="not-found">文章不存在</div>
  </div>
</template>

<script setup>
import { ref, onMounted } from 'vue'
import { useRoute } from 'vue-router'
import { getArticle } from '../api'

const route = useRoute()
const article = ref(null)
const loading = ref(true)

onMounted(async () => {
  try {
    article.value = await getArticle(route.params.id)
  } catch {
    article.value = null
  } finally {
    loading.value = false
  }
})
</script>

<style scoped>
.detail-page {
  max-width: 780px;
}
.back-link {
  display: inline-block;
  margin-bottom: 20px;
  font-size: 14px;
  color: var(--text-secondary);
}
.back-link:hover {
  color: var(--text-primary);
}
.detail-card {
  background: var(--bg-card);
  border-radius: var(--radius-card);
  padding: 28px;
  box-shadow: var(--shadow-card);
}
.detail-header {
  display: flex;
  align-items: center;
  gap: 12px;
  margin-bottom: 16px;
}
.platform-badge {
  color: #fff;
  font-size: 12px;
  padding: 3px 10px;
  border-radius: 10px;
}
.heat {
  font-size: 13px;
  font-weight: 600;
}
.detail-title {
  font-size: 24px;
  font-weight: 700;
  line-height: 1.4;
  color: var(--text-primary);
  margin-bottom: 12px;
}
.detail-time {
  font-size: 13px;
  color: var(--text-muted);
  display: block;
  margin-bottom: 20px;
}
.detail-summary {
  font-size: 15px;
  line-height: 1.8;
  color: var(--text-secondary);
  margin-bottom: 24px;
}
.source-link {
  display: inline-block;
  color: var(--tab-active-bg);
  font-size: 14px;
  font-weight: 500;
  padding: 8px 16px;
  border: 1px solid var(--border-color);
  border-radius: 8px;
  transition: all 0.2s;
}
.source-link:hover {
  border-color: var(--tab-active-bg);
}
.loading, .not-found {
  text-align: center;
  padding: 80px 0;
  color: var(--text-muted);
  font-size: 15px;
}
</style>
```

- [ ] **Step 2: Commit**

```bash
git add -A && git commit -m "feat: create DetailView page"
```

---

### Task 19: 创建 AboutView 和 ContactView

**Files:**
- Create: `frontend/src/views/AboutView.vue`
- Create: `frontend/src/views/ContactView.vue`

- [ ] **Step 1: 创建关于页面**

Create `frontend/src/views/AboutView.vue`:

```vue
<template>
  <div class="container static-page">
    <div class="static-card">
      <h1>关于 每日热点</h1>
      <p>每日热点是一个跨平台热点内容聚合网站，汇聚抖音、小红书、油管、新闻等多平台实时热点话题。</p>
      <p>我们通过实时数据采集技术，将各个平台的热门内容集中展示，帮助你一站式掌握全网热点趋势。</p>
      <h2>数据来源</h2>
      <p>目前覆盖以下平台的热点内容：</p>
      <ul>
        <li>🎵 抖音 — 热门话题与挑战</li>
        <li>📕 小红书 — 爆款笔记与打卡</li>
        <li>▶️ 油管 — 热门视频与创作</li>
        <li>📰 新闻 — 实时新闻与政策</li>
      </ul>
    </div>
  </div>
</template>

<style scoped>
.static-page {
  max-width: 780px;
}
.static-card {
  background: var(--bg-card);
  border-radius: var(--radius-card);
  padding: 32px;
  box-shadow: var(--shadow-card);
}
.static-card h1 {
  font-size: 22px;
  margin-bottom: 16px;
  color: var(--text-primary);
}
.static-card h2 {
  font-size: 18px;
  margin: 24px 0 12px;
  color: var(--text-primary);
}
.static-card p {
  font-size: 15px;
  line-height: 1.8;
  color: var(--text-secondary);
  margin-bottom: 8px;
}
.static-card ul {
  padding-left: 20px;
}
.static-card li {
  font-size: 14px;
  line-height: 2;
  color: var(--text-secondary);
}
</style>
```

- [ ] **Step 2: 创建联系页面**

Create `frontend/src/views/ContactView.vue`:

```vue
<template>
  <div class="container static-page">
    <div class="static-card">
      <h1>联系我们</h1>
      <p>如果你有任何问题、建议或合作意向，欢迎通过以下方式联系我们。</p>
      <div class="contact-info">
        <div class="contact-item">
          <span class="contact-label">邮箱</span>
          <span>743379974@qq.com</span>
        </div>
        <div class="contact-item">
          <span class="contact-label">GitHub</span>
          <a href="https://github.com" target="_blank" rel="noopener">github.com/hot-topics</a>
        </div>
      </div>
    </div>
  </div>
</template>

<style scoped>
.static-page {
  max-width: 780px;
}
.static-card {
  background: var(--bg-card);
  border-radius: var(--radius-card);
  padding: 32px;
  box-shadow: var(--shadow-card);
}
.static-card h1 {
  font-size: 22px;
  margin-bottom: 16px;
  color: var(--text-primary);
}
.static-card p {
  font-size: 15px;
  line-height: 1.8;
  color: var(--text-secondary);
  margin-bottom: 24px;
}
.contact-info {
  display: flex;
  flex-direction: column;
  gap: 16px;
}
.contact-item {
  display: flex;
  gap: 16px;
  align-items: center;
}
.contact-label {
  font-size: 13px;
  font-weight: 600;
  color: var(--text-muted);
  min-width: 60px;
}
.contact-item span,
.contact-item a {
  font-size: 14px;
  color: var(--text-primary);
}
.contact-item a:hover {
  text-decoration: underline;
}
</style>
```

- [ ] **Step 3: Commit**

```bash
git add -A && git commit -m "feat: create AboutView and ContactView pages"
```

---

### Task 20: 端到端验证与启动

- [ ] **Step 1: 清除旧构建文件并重启 Django**

先确保 Django 在运行。如果之前的服务器停了：

```bash
cd "c:\Users\Ma191\Desktop\项目2" && .venv/Scripts/python manage.py runserver &
```

- [ ] **Step 2: 启动 Vite 开发服务器**

```bash
cd "c:\Users\Ma191\Desktop\项目2\frontend" && npx vite --host &
```

- [ ] **Step 3: 验证首页加载**

打开浏览器访问 http://localhost:5173/

Expected:
- 页面显示 "🔥 每日热点" 顶栏
- 平台 Tabs 可见（全部 / 抖音 / 小红书 / 油管 / 新闻）
- 如果数据库中无文章，显示"暂无热点数据"
- "🌙" 按钮可切换暗色模式
- 顶栏"关于""联系"链接可点击跳转

- [ ] **Step 4: 验证 API 代理想通**

```bash
curl -s http://localhost:5173/api/platforms/ | python -m json.tool
```

Expected: Vite 代理转发到 Django，返回平台列表 JSON

- [ ] **Step 5: 运行全部测试**

```bash
cd "c:\Users\Ma191\Desktop\项目2" && .venv/Scripts/python manage.py test myapp -v 2
```

Expected: 所有测试 PASS

- [ ] **Step 6: Commit**

```bash
git add -A && git commit -m "feat: complete frontend pages and E2E verification"
```

---

### 后续任务（不在本次范围但按需可做）

1. **定时调度** — 添加简单的后台线程定时拉取，或配置系统 cron
2. **Vue 单元测试** — 引入 Vitest + @vue/test-utils
3. **响应式优化** — 移动端布局微调
4. **部署配置** — 生产环境 Nginx 反向代理 + Vue 静态构建
