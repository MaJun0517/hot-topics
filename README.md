# 🔥 每日热点聚合平台

> 多平台热点聚合平台：后端池多通道采集（当前可用微博/百度/B站），AI 关键词提取 + 情感分析 + LLM 趋势解读，排行榜/信息流双模式展示，飞书一键推送。AI 工作台（对话式助手）规划中。

![Python](https://img.shields.io/badge/Python-3.13-3776AB?logo=python)
![Django](https://img.shields.io/badge/Django-6.0-092E20?logo=django)
![Vue](https://img.shields.io/badge/Vue-3.5-4FC08D?logo=vuedotjs)
![PostgreSQL](https://img.shields.io/badge/PostgreSQL-18-4169E1?logo=postgresql)
![License](https://img.shields.io/badge/license-MIT-green)

---

## ✨ 核心特性

| 特性 | 说明 |
|------|------|
| 🎯 **多后端采集** | `public_api`（公开 JSON API）+ Crawl4AI/Firecrawl 渲染 + Agent-Reach/AnySearch，后端池化可扩展（`Source` 配置驱动） |
| ⚡ **并发抓取** | `ThreadPoolExecutor` 源级并行抓取，upsert + 下榜删除 + 热度快照 |
| 🤖 **AI 分析** | jieba TF-IDF 关键词提取 + 词典情感分析 + DeepSeek LLM 趋势摘要 |
| 🎨 **双模式展示** | 有热度值的平台（微博/百度/B站）→ 排行榜；无热度值的平台 → 信息流卡片 |
| 📊 **AI 趋势面板** | 右侧栏展示：关键词云、情感分布柱状图、LLM 跨平台洞察 |
| 🔐 **Token 认证** | 注册/登录/退出完整认证体系，Axios 拦截器自动携带 Token |
| 🐳 **Docker 部署** | 多阶段构建，PostgreSQL + Gunicorn 生产就绪 |
| 🔄 **一键刷新** | 前端触发后端并发拉取 + AI 分析（进程内编排）+ 飞书推送 |

---

## 🚀 快速开始

### 环境要求
- Python 3.12+ · Node.js 18+ · PostgreSQL 18
- (可选) Docker & Docker Compose

### 本地开发

```bash
# 1. 克隆项目
git clone <repo-url> && cd hot-topics

# 2. 后端
python -m venv .venv && source .venv/Scripts/activate   # Windows
pip install -r requirements.txt
cp .env.example .env        # 编辑 .env：DATABASE_URL / SECRET_KEY / AI_LLM_* / FEISHU_USER_ID
python manage.py migrate
python manage.py seed_platforms
python manage.py seed_sources
python manage.py runserver  # :8000

# 3. 前端（新终端）
cd frontend && npm install && npm run dev   # :5175

# 4. 访问
# 前端: http://localhost:5175 · 后台: http://localhost:8000/admin
```

### Docker 一键部署

```bash
docker compose --profile dev up -d   # 开发模式
docker compose up -d                 # 生产模式
```

---

## 📚 文档

| 文档 | 内容 |
|------|------|
| [CLAUDE.md](CLAUDE.md) | 开发者核心信息 + 文档索引 |
| [docs/architecture.md](docs/architecture.md) | 架构详解 + 数据模型 |
| [docs/development.md](docs/development.md) | 开发指南 |
| [docs/api-reference.md](docs/api-reference.md) | API 端点 |
---



## 📡 API 概览

| 方法 | 路径 | 说明 |
|------|------|------|
| GET | `/api/platforms/` | 平台列表（含 display_type） |
| GET | `/api/articles/?platform=weibo` | 按平台筛选文章 |
| GET | `/api/articles/?q=关键词` | 标题/摘要搜索 |
| GET | `/api/articles/:id/` | 文章详情（含 AI 分析字段） |
| GET | `/api/trends/` | AI 趋势概览（关键词云+情感分布+LLM摘要） |
| POST | `/api/auth/register/` `/api/auth/login/` | 注册 / 登录（返回 Token） |
| POST | `/api/refresh/` | 一键刷新：抓取 + AI 分析 + 飞书推送（需 Token） |
| POST | `/api/analyze/` | 触发 AI 分析（需 Token，`?llm=1` 含 LLM） |

完整端点见 [docs/api-reference.md](docs/api-reference.md)。

---

## 📂 项目结构

```
├── myapp/
│   ├── models.py             # Platform + HotArticle（含 hot_level / ai_summary_type）
│   ├── views.py              # DRF 端点 + 刷新/AI 编排 + 趋势概览
│   ├── services/
│   │   ├── collectors/       # 采集后端池（public_api/crawl4ai/firecrawl/agent_reach/anysearch + run_source 路由）
│   │   ├── ingest.py         # 编排层（进程内，无 subprocess 重入）
│   │   ├── feishu.py         # 飞书推送
│   │   └── ai.py             # jieba + 情感 + LLM
│   └── management/commands/  # fetch_hot / analyze_hot / seed_platforms / seed_sources（薄包装）
├── myproject/                # Django 配置（django-environ 读 .env）
├── frontend/                 # Vue 3 + Vite（dev 端口 5175）
├── docs/                     # 分文档（架构/开发/采集/AI/飞书/API/修复记录）
├── Dockerfile / docker-compose.yml
└── start.bat
```

## 🔧 管理命令

```bash
python manage.py fetch_hot [--source <slug>]  # 抓取全部（或指定源，upsert + 下榜删除）
python manage.py analyze_hot --all            # AI 分析 + LLM 趋势摘要
python manage.py seed_platforms               # 初始化 8 平台
python manage.py test myapp.tests             # 运行测试
```

## 📝 License

MIT
