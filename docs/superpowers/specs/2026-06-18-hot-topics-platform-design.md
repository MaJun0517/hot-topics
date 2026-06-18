# 每日热点聚合平台 — 设计文档

**日期：** 2026-06-18
**状态：** 已确认

---

## 1. 项目概述

一个跨平台热点内容聚合网站，汇聚抖音、小红书、油管、新闻等多平台实时热点，通过 Django 中间层调用 AnySearch API 获取数据并存入数据库，Vue 3 前端通过 REST API 展示。

## 2. 技术架构

- **前端：** Vue 3 + Vite + Vue Router + Axios（独立开发服务器 `:5173`）
- **后端：** Django 6.0 + Django REST Framework（`:8000`）
- **数据库：** SQLite
- **数据源：** AnySearch API (实时搜索服务)
- **架构模式：** 前后端分离，REST API 通信，CORS 跨域

### 架构图

```
┌──────────────────────────────────────────────┐
│                  用户浏览器                    │
│            http://localhost:5173              │
└─────────────────┬────────────────────────────┘
                  │
   ┌──────────────┴──────────────┐
   │                             │
┌──┴────────┐            ┌──────┴──────┐
│ Vue 3 SPA │  REST API  │   Django    │
│ Vite :5173│←─axios────→│   :8000     │
│           │  + CORS    │             │
│ 页面:     │            │ /api/ 接口  │
│ - 首页    │            │ /admin/ 后台│
│ - 详情    │            │             │
│ - 关于    │            │ 定时任务     │
│ - 联系    │            │ anysearch   │
└───────────┘            └─────┬───────┘
                               │
                          ┌────┴────┐
                          │ SQLite  │
                          └─────────┘
```

## 3. 视觉设计

- **默认主题：** 亮色模式（白底 + 浅灰背景 #f8f9fa，白卡片 + 微弱阴影）
- **暗色模式：** 深色背景 #0f0f1a + 深色卡片 #1a1a2e，右上角切换按钮
- **平台配色：** 每个平台独立主题色（抖音红 #e94560、小红书粉 #f778ba、油管橙 #ff7b72、新闻蓝 #58a6ff）
- **卡片风格：** 圆角 12px，顶部 3px 彩色条，二列网格布局（响应式）
- **平台标签：** 圆角药丸形 Tabs，选中态填充色，未选中态边框

## 4. 后端设计

### 4.1 数据模型

**Platform（平台）**
| 字段 | 类型 | 说明 |
|------|------|------|
| name | CharField(50) | 平台名称 |
| slug | SlugField(unique) | URL 标识 |
| color | CharField(7) | 主题色 #hex |
| icon | CharField(10) | 图标 emoji |
| sort_order | IntegerField | 排序 |
| is_active | BooleanField | 启用状态 |

**HotArticle（热点文章）**
| 字段 | 类型 | 说明 |
|------|------|------|
| title | CharField(200) | 标题 |
| summary | TextField | 摘要 |
| source_url | URLField | 原文链接 |
| platform | FK → Platform | 所属平台 |
| heat_score | IntegerField | 热度值 |
| cover_image | URLField | 封面图（可选） |
| published_at | DateTimeField | 发布时间 |
| created_at | DateTimeField | 入库时间 |
| updated_at | DateTimeField | 更新时间 |

索引：`(platform, -heat_score)` 联合索引。

### 4.2 REST API

| 方法 | 路径 | 说明 |
|------|------|------|
| GET | `/api/platforms/` | 平台列表 |
| GET | `/api/articles/` | 文章列表（`?platform=slug` 筛选，`?q=` 搜索） |
| GET | `/api/articles/:id/` | 文章详情 |

### 4.3 数据采集

Django 管理命令 / 定时任务调用 AnySearch API 拉取各平台热点，存入数据库。支持按需手动刷新。

## 5. 前端设计

### 5.1 页面结构

```
src/
├── App.vue              # 根组件（布局壳）
├── main.js              # 入口
├── router/index.js      # 路由配置
├── api/index.js         # Axios + API 封装
├── stores/theme.js      # Pinia 亮/暗主题状态
├── components/
│   ├── AppHeader.vue    # 顶栏：Logo + 导航 + 暗色切换
│   ├── AppFooter.vue    # 底栏
│   ├── PlatformTabs.vue # 平台 Tab 切换
│   ├── ArticleCard.vue  # 文章卡片
│   └── ArticleList.vue  # 卡片网格
├── views/
│   ├── HomeView.vue     # 首页
│   ├── DetailView.vue   # 详情页
│   ├── AboutView.vue    # 关于页
│   └── ContactView.vue  # 联系页
└── assets/styles/
    ├── variables.css    # CSS 变量（亮/暗）
    └── global.css       # 全局样式
```

### 5.2 路由表

| 路径 | 页面 | 说明 |
|------|------|------|
| `/` | HomeView | 首页列表 |
| `/article/:id` | DetailView | 文章详情 |
| `/about` | AboutView | 关于 |
| `/contact` | ContactView | 联系 |

### 5.3 主题切换

- CSS 变量 + `[data-theme="dark"]` 选择器
- Pinia 管理当前主题状态
- localStorage 持久化用户选择
- 右上角按钮一键切换

## 6. 数据流

```
AnySearch API ──→ Django 定时任务 ──→ SQLite ──→ Django REST API ──→ Vue Axios ──→ 用户浏览器
     (拉取)          (存储)          (查询)        (JSON 响应)        (渲染)
```

## 7. 代码组织（项目目录）

```
项目2/
├── manage.py              # Django 入口
├── db.sqlite3             # 数据库
├── requirements.txt       # Python 依赖
├── myproject/             # Django 项目配置
│   ├── settings.py
│   └── urls.py
├── myapp/                 # Django 应用
│   ├── models.py          # Platform + HotArticle
│   ├── serializers.py     # DRF 序列化器
│   ├── views.py           # API 视图
│   ├── urls.py            # API 路由
│   ├── admin.py           # 后台注册
│   └── management/
│       └── commands/
│           └── fetch_hot.py  # 拉取热点管理命令
├── frontend/              # Vue 3 前端（Vite 脚手架）
│   ├── package.json
│   ├── vite.config.js
│   └── src/               # 见 5.1 组件树
└── docs/superpowers/specs/
    └── 2026-06-18-hot-topics-platform-design.md
```
