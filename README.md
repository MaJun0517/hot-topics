# 🔥 每日热点聚合平台

> 一键拉取抖音、微博、头条、小红书、央视新闻、YouTube 六大平台实时热点，AI 关键词提取 + 情感分析 + LLM 趋势解读，智能适配排行榜/信息流双模式展示。

![Python](https://img.shields.io/badge/Python-3.13-3776AB?logo=python)
![Django](https://img.shields.io/badge/Django-6.0-092E20?logo=django)
![Vue](https://img.shields.io/badge/Vue-3.5-4FC08D?logo=vuedotjs)
![Docker](https://img.shields.io/badge/Docker-ready-2496ED?logo=docker)
![License](https://img.shields.io/badge/license-MIT-green)

---

## ✨ 核心特性

| 特性 | 说明 |
|------|------|
| 🎯 **官方数据源** | 直接调用抖音/微博/头条官方 JSON API，非搜索引擎二次抓取 |
| ⚡ **并发抓取** | `ThreadPoolExecutor` 6 平台并行抓取，5-10 秒完成全部刷新 |
| 🤖 **AI 分析** | jieba TF-IDF 关键词提取 + 词典情感分析 + DeepSeek LLM 趋势摘要 |
| 🎨 **双模式展示** | 有热度值的平台（抖音/微博/头条）→ 排行榜模式；无热度值的平台（小红书/央视/油管）→ 信息流卡片 |
| 📊 **AI 趋势面板** | 右侧栏实时展示：关键词云、情感分布柱状图、LLM 生成的跨平台洞察 |
| 🌙 **明暗主题** | CSS 变量驱动的完整亮/暗色主题切换，localStorage 持久化 |
| 🔐 **Token 认证** | 注册/登录/退出完整的用户认证体系，Axios 拦截器自动携带 Token |
| 🐳 **Docker 部署** | 多阶段构建，PostgreSQL + Gunicorn 生产就绪 |
| 🔄 **一键刷新** | 前端触发后端并发拉取 + AI 分析联动，页面自动更新 |
| 📲 **飞书推送** | 点击刷新按钮自动抓取+分析+推送飞书，全平台 Top3 热点速报 |

---

## 🏗️ 技术架构

```
┌──────────────────┐     ┌──────────────────┐
│   Vue 3 前端      │────▶│  Django DRF API  │
│   Vite + Pinia   │     │  Token Auth      │
│   Vue Router     │     │  PageNumber Pag. │
└──────────────────┘     └────────┬─────────┘
                                  │
                    ┌─────────────┼─────────────┐
                    │             │             │
               ┌────▼────┐  ┌────▼────┐  ┌────▼────┐
               │ 抖音 API │  │ 微博 API │  │ 头条 API │  ...
               │ iesdouyin│  │ weibo   │  │ toutiao │
               └─────────┘  └─────────┘  └─────────┘
                    并发抓取 (ThreadPoolExecutor)
                              │
                    ┌─────────▼─────────┐
                    │   AI 分析流水线    │
                    │ jieba → 情感 → LLM │
                    └───────────────────┘
```

### 数据流
1. 用户点击刷新 → `POST /api/refresh/` → Django 子进程
2. `fetch_hot` 命令清空旧数据 + 6 线程并发抓取 → 写入 SQLite
3. `analyze_hot` 命令 jieba 关键词 + 情感分析 + LLM 趋势摘要
4. 生成飞书 Markdown 速报 → `lark-cli` 推送到飞书
5. 前端重新加载 → 按平台 `display_type` 渲染排行榜/信息流 + AI 趋势面板

---

## 🚀 快速开始

### 环境要求
- Python 3.12+
- Node.js 22+
- (可选) Docker & Docker Compose

### 本地开发

```bash
# 1. 克隆项目
git clone <repo-url> && cd 项目2

# 2. 后端
python -m venv .venv && source .venv/Scripts/activate  # Windows
# python -m venv .venv && source .venv/bin/activate     # macOS/Linux
pip install -r requirements.txt
cp .env.example .env   # 编辑 .env 填入配置
python manage.py migrate
python manage.py runserver

# 3. 前端 (新终端)
cd frontend
npm install
npm run dev

# 4. 访问
# 前端: http://localhost:5175
# 后台: http://localhost:8000/admin
```

### Docker 一键部署

```bash
# 开发模式（Django + Vue 热重载）
docker compose --profile dev up -d

# 生产模式
docker compose up -d
```

---

## 📡 API 接口

| 方法 | 路径 | 说明 |
|------|------|------|
| GET | `/api/platforms/` | 平台列表（含 display_type） |
| GET | `/api/articles/?platform=douyin` | 按平台筛选文章 |
| GET | `/api/articles/?q=关键词` | 标题/摘要搜索 |
| GET | `/api/articles/?ordering=-heat_score` | 按热度排序 |
| GET | `/api/articles/:id/` | 文章详情（含 AI 分析字段） |
| GET | `/api/trends/` | AI 趋势概览（关键词云+情感分布+LLM摘要） |
| GET | `/api/trends/?platform=douyin` | 单平台趋势概览 |
| POST | `/api/auth/register/` | 用户注册 |
| POST | `/api/auth/login/` | 用户登录（返回 Token） |
| POST | `/api/refresh/` | 触发数据刷新 + AI 分析 + 飞书推送（需 Token） |
| POST | `/api/analyze/` | 触发 AI 分析（需 Token） |

---

## 📂 项目结构

```
├── myapp/                    # Django 应用
│   ├── models.py             # Platform + HotArticle (含 ai_* 字段)
│   ├── views.py              # DRF ViewSet + Auth + Refresh + TrendOverview
│   ├── serializers.py        # 序列化器
│   ├── services/
│   │   └── ai.py             # jieba 关键词(120+停用词) + 词典情感 + LLM
│   └── management/commands/
│       ├── fetch_hot.py      # 核心：6 平台并发抓取（先清后导）
│       └── analyze_hot.py    # AI 分析编排（--all 含 LLM 摘要）
├── myproject/                # Django 配置
│   └── settings.py           # django-environ 环境变量管理
├── frontend/                 # Vue 3 前端
│   └── src/
│       ├── components/       # ArticleCard, FeedCard, FeedGrid, PlatformTabs, TrendSidebar
│       ├── views/            # HomeView, DetailView
│       ├── stores/           # Pinia (auth, theme)
│       └── api/              # Axios API 层 (差异化超时: 30s/60s/120s)
├── Dockerfile                # 多阶段构建
├── docker-compose.yml        # 服务编排
├── .github/workflows/ci.yml  # CI/CD 自动化
└── README.md
```

---

## 🔧 管理命令

```bash
# 拉取全部平台热点（并发，先清空旧数据再导入新数据）
python manage.py fetch_hot

# 拉取指定平台
python manage.py fetch_hot --platform douyin

# AI 分析（jieba 关键词 + 情感分析）
python manage.py analyze_hot

# AI 分析 + LLM 趋势摘要（需 .env 配置 AI_LLM_*）
python manage.py analyze_hot --all

# 运行测试
python manage.py test myapp.tests
```

---

## 📝 License

MIT
