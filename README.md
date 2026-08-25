# 🔥 每日热点聚合平台

> 面向网络内容创作者的热点雷达：多平台热点聚合（微博/百度/B站可用）+ AI 分析 + 对话式 AI 工作台 + 飞书推送。P1 采集层、P2 AI 工作台后端、P3 前端整体重构（App Shell）均已交付。

![Python](https://img.shields.io/badge/Python-3.13-3776AB?logo=python)
![Django](https://img.shields.io/badge/Django-6.0-092E20?logo=django)
![Vue](https://img.shields.io/badge/Vue-3.5-4FC08D?logo=vuedotjs)
![PostgreSQL](https://img.shields.io/badge/PostgreSQL-18-4169E1?logo=postgresql)
![License](https://img.shields.io/badge/license-MIT-green)

---

## ✨ 核心特性

| 特性 | 说明 |
|------|------|
| 🎯 **多后端采集** | `public_api`（公开 JSON API）+ Crawl4AI/Firecrawl 渲染 + Agent-Reach/AnySearch，后端池化（`Source` 配置驱动），当前可用微博/百度/B站 |
| ⚡ **并发抓取** | `ThreadPoolExecutor` 源级并行抓取，upsert + 下榜删除 + 热度快照（HeatSnapshot） |
| 🔥 **上升话题** | 基于「新上榜 + 热度快速升温」识别上升信号，首页「上升话题」区块展示 |
| 🤖 **AI 工作台** | LangGraph 智能体（DeepSeek fast/reason）+ 11 个工具（热点查询/图表/报告导出/飞书推送/网页调研等）+ **类 Claude 写操作审批** + SSE 流式聊天 |
| 🎨 **AI 分析** | jieba TF-IDF 关键词 + 词典情感 + DeepSeek LLM 趋势摘要（跨平台洞察） |
| 🏗️ **App Shell UI** | 左导航（热点浏览/AI工作台/采集状态）+ 顶栏 + 白底冷色设计令牌，移动端侧栏折叠 |
| 🔓 **匿名可用** | 全站无需登录即可使用（AI 工作台会话归属 guest 作用域）；登录可选，用于个人会话持久化 |
| 🔄 **一键刷新** | 前端触发后端并发拉取 + AI 分析（进程内编排）+ 飞书推送 |

---

## 🚀 快速开始

### 本地开发

```bash
# 1. 克隆项目
git clone <repo-url> && cd hot-topics

# 2. 后端：创建 .env（参考 .env.example），装依赖，初始化库
pip install -r requirements.txt
python manage.py migrate
python manage.py seed_platforms
python manage.py seed_sources
python manage.py createsuperuser

# 3. 前端
cd frontend && npm install && npm run dev   # http://localhost:5175

# 4. 启动后端（另开终端）
python manage.py runserver 0.0.0.0:8000     # http://localhost:8000/api/
```

> Windows 直接双击 `start.bat` 一键启动前后端。

### 抓取与 AI 分析

```bash
python manage.py fetch_hot                          # 抓取（upsert）
python manage.py analyze_hot                        # jieba 分析
python manage.py analyze_hot --all                  # 含 LLM 摘要
```

---

## 🧭 主要页面

| 路径 | 页面 |
|------|------|
| `/` | 热点浏览：平台切换 + 热榜（排名/热度/爆热标签/情感/关键词）+ 上升话题 + AI 洞察卡 |
| `/article/:id` | 详情页：单篇热点 + AI 分析 + 热度轨迹（SVG 走势） |
| `/ai` | AI 工作台：对话式智能体（SSE 流式 + 工具卡片 + 审批卡 + 图表/报告 + 会话搜索/用量面板） |
| `/collection` | 采集状态：源健康列表 + 上升话题 |

---

## 🏗️ 架构一览

```
前端 Vue 3（App Shell：左导航 + 顶栏 + 内容区）
     │ REST + SSE
Django 6 / DRF / PostgreSQL 18
 ├─ 采集层   services/collectors/ 后端池 → Source 配置驱动 → save_items(upsert)
 ├─ 编排层   services/ingest.py（进程内，无 subprocess 重入）
 ├─ AI 工作台 services/ai_agent/（LangGraph 图 + 工具注册表 + SSE 流式 + 审批 + 用量）
 └─ 分析     services/ai.py（jieba + 情感 + LLM）
```

## 📚 文档索引

| 文档 | 内容 |
|------|------|
| [CLAUDE.md](CLAUDE.md) | 项目关键事实与常用命令（改代码前必读） |
| [docs/architecture.md](docs/architecture.md) | 架构详解 + 数据模型 + 数据流 |
| [docs/development.md](docs/development.md) | 开发指南：环境、命令、测试、前端交互 |
| [docs/data-collection.md](docs/data-collection.md) | 抓取机制、数据源、各平台采集器注意事项 |
| [docs/ai-analysis.md](docs/ai-analysis.md) | AI 分析（jieba 关键词 / 情感 / LLM 摘要） |
| [docs/feishu-integration.md](docs/feishu-integration.md) | 飞书推送（含 lark-cli 的坑） |
| [docs/api-reference.md](docs/api-reference.md) | API 端点、trends 结构、AI 工作台端点 |
| [docs/fix-history.md](docs/fix-history.md) | 已知问题 & 修复记录 |

## 🧪 测试

```bash
python manage.py test myapp.tests      # 122 个测试
```

---

## 📄 许可证

MIT
