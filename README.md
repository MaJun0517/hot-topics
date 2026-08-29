# 🔥 热点资讯

> 面向网络内容创作者的热点雷达：多平台热榜聚合（微博/百度/抖音/B站）+ 官方权威新闻（央视/凤凰/联合早报/财新）+ 对话式 AI 工作台。P1 采集层、P2 AI 工作台后端、P3 前端整体重构（App Shell）、P4 资讯平台化改造均已交付。

![Python](https://img.shields.io/badge/Python-3.13-3776AB?logo=python)
![Django](https://img.shields.io/badge/Django-6.0-092E20?logo=django)
![Vue](https://img.shields.io/badge/Vue-3.5-4FC08D?logo=vuedotjs)
![PostgreSQL](https://img.shields.io/badge/PostgreSQL-18-4169E1?logo=postgresql)
![License](https://img.shields.io/badge/license-MIT-green)

---

## ✨ 核心特性

| 特性 | 说明 |
|------|------|
| 🎯 **多后端采集** | `public_api`（公开 JSON API）+ Crawl4AI 渲染 + **Playwright**（SPA/XHR 截获）+ **RSSHub**（自托管 RSS 生成器）+ AnySearch（末级兜底），后端池化（`Source` 配置驱动） |
| 🔥 **双模块** | 平台按 `Platform.category`(hot/news) 分流：**热榜模块**（微博/百度/抖音/B站，写 HotArticle）+ **新闻模块**（官方权威 4 源 → NewsItem + 资讯流） |
| ⚡ **并发抓取** | `ThreadPoolExecutor` 源级并行抓取，upsert + 下榜删除 + 热度快照（HeatSnapshot） |
| 🏠 **聚合首页** | 总览：数据统计卡 + 各平台热榜 2×2 + 新闻资讯来源卡片；点平台卡片/侧栏平台项**弹出详细热榜窗口**（Top100，多开可拖动）、点新闻来源卡片**弹出新闻弹窗**（Top50） |
| 🗞 **新闻模块** | `news.py` 漏斗（硬过滤→去重→借热度→聚类→AI精筛）产出官方权威新闻（央视/凤凰/联合早报/财新），首页按来源分卡片、点击弹窗看全量 |
| 🤖 **AI 工作台** | LangGraph 智能体（DeepSeek fast/reason）+ 工具注册表 + **类 Claude 写操作审批** + **停止生成** + **token 级流式**（逐 token SSE）+ 节点式消息；工具结果结构化展示；**上下文窗口占用 / 缓存命中率 / 累计费用**统计 |
| 🧠 **语义检索（pgvector）** | bge-small-zh 本地向量 + HNSW 索引；AI 工作台 `semantic_search` 工具 + `/api/search/semantic/` + 首页「选题相似推荐」；采集增量自动嵌入（三入口覆盖） |
| 🏗️ **App Shell UI** | 可收起侧栏（含平台分类）+ 设置弹窗（系统设置/账号管理）+ **深色模式**（令牌层覆盖，localStorage 持久化） |
| 🔓 **匿名可用** | 全站无需登录即可使用（AI 工作台会话归属 guest 作用域）；登录可选，用于个人会话持久化 |
| 🔄 **一键采集** | 侧栏一键采集触发后端并发拉取 + 新闻漏斗 + **AI 分析自动跟跑**（进程内编排） |
| 📲 **飞书集成** | **Card 2.0 交互卡片推送**（热点速报=AI 分析+全平台 Top10；每日要闻=AI 分析+各来源前 3 条）+ 推送历史落库 + 采集页一键推送；**bot 对话中继**（`manage.py feishu_chat`：飞书私聊 → AI 工作台 → 回复，多轮上下文，直连 OpenAPI 发送） |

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

> Windows 直接双击 `start.bat` 一键启动前后端。RSSHub 自托管：`docker compose up -d rsshub redis`（新闻官方源依赖）。

### 采集与要闻

```bash
python manage.py fetch_hot                          # 抓取热榜（微博/百度/抖音/B站）
python manage.py fetch_news                         # 新闻漏斗（官方源 → NewsItem + 每日要闻）
python manage.py news_digest                        # 重跑要闻精筛（不重采）
python manage.py login_session <slug>               # Playwright 登录会话（抖音/知乎类需登录的源）
python manage.py embed_content                      # 语义向量回填/增量（pgvector 扩展已装、向量已回填，日常无需手动跑）
```

---

## 🧭 主要页面

| 路径 | 页面 |
|------|------|
| `/` | 总览：统计卡 + 各平台热榜 2×2 + 新闻资讯来源卡片；点平台卡片/侧栏平台项弹**平台热榜窗口**（Top100，多开可拖动）、点新闻来源卡片弹**新闻弹窗**（Top50，点击条目进详情页） |
| `/news/:id` | 新闻详情：官方源正文（HTML 排版） |
| `/ai` | AI 工作台：悬浮对话卡（token 级流式 + 工具/审批/图表/报告卡 + 停止生成；详情栏含上下文窗口/缓存命中率/费用；会话栏固定不可收起） |
| `/collection` | 采集状态：源健康列表 |

---

## 🏗️ 架构一览

```
前端 Vue 3（App Shell：左导航 + 顶栏 + 内容区）
     │ REST + SSE
Django 6 / DRF / PostgreSQL 18
 ├─ 采集层   services/collectors/ 后端池（public_api/crawl4ai/playwright/rsshub/anysearch/agent_reach）
 │            → Source 配置驱动 → save_items(upsert) / news.run_news_funnel
 ├─ 编排层   services/ingest.py（进程内，无 subprocess 重入）
 ├─ 新闻     services/news.py（采集漏斗 + 每日要闻）
 ├─ AI 工作台 services/ai_agent/（LangGraph 图 + 工具注册表 + SSE 流式 + 审批 + 用量）
 └─ 语义检索 services/embeddings.py + semantic.py（pgvector + bge-small-zh 本地向量）
```

## 📚 文档索引

| 文档 | 内容 |
|------|------|
| [CLAUDE.md](CLAUDE.md) | 项目关键事实与常用命令（改代码前必读） |
| [docs/api-reference.md](docs/api-reference.md) | API 端点、trends 结构、AI 工作台端点 |
| [docs/fix-history.md](docs/fix-history.md) | 已知问题 & 修复记录 |

## 🧪 测试

```bash
python manage.py test myapp.tests      # 225 个测试，全部通过
```

---

## 📄 许可证

MIT
