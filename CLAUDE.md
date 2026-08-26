# CLAUDE.md

每日热点平台 — 多平台热点聚合 + AI 分析 + 对话式 AI 工作台 + 飞书推送。后端 Django 6 + DRF + PostgreSQL 18，前端 Vue 3 + Vite（App Shell）。P1 采集层 / P2 AI 工作台后端 / P3 前端整体重构均已交付。

## 快速启动

```bash
start.bat   # 或手动：manage.py runserver 0.0.0.0:8000 + cd frontend && npm run dev
```

访问：前端 `http://localhost:5175` · API `http://localhost:8000/api/` · 后台 `http://localhost:8000/admin/`

## 关键事实（改代码前必读）

- **端口**：前端 **5175**（不是 5173，与其它项目冲突）、后端 8000
- **数据库**：PostgreSQL 18，独立库/账号 `hot_topics`，`DATABASE_URL` 在 `.env`（未入库）
- **配置**：一律走 `.env`（SECRET_KEY / DATABASE_URL / AI_LLM_* / DEEPSEEK_* / FEISHU_USER_ID / CORS_ORIGINS），源码无硬编码凭据
- **采集**：`myapp/services/collectors/` 后端池（public_api / crawl4ai / firecrawl / agent_reach / anysearch / **rsshub** / **playwright**）+ `Source` 模型 + `run_source` 按后端链路由，统一返回 `CollectedItem`；加源零侵入。限速（`COLLECT_MIN_INTERVAL_SECONDS` 每后端限速）与并发（`COLLECT_MAX_WORKERS`）均已接线
- **双模块**：平台按 `Platform.category`（hot/news）分流——**热榜模块**（微博/百度/抖音/B站）写 `HotArticle`；**新闻模块**（news 分类源）写独立 `NewsItem` 表 + 每日要闻（`myapp/services/news.py` 漏斗：硬过滤→去重→借热度→聚类→AI精筛，LLM 只打候选集 cap 40；新闻只保留**官方权威**，科技板块已移除——与抖音热榜覆盖重叠）
- **当前可用源**（seed_sources 默认）：
  - HOT：微博/B站 → `public_api`；百度 → `crawl4ai`→`firecrawl`→`anysearch`；抖音 → `playwright`(intercept 截热榜 XHR，实测 51 条，**采集时勿挂代理/梯子**，字段已适配 `word_list`)→`firecrawl`（弱源知乎/头条/油管及无源平台已移除）
  - NEWS：**官方权威**（央视/凤凰/联合早报/财新，rsshub 路由实测可用；科技/AI企业/GitHub 板块已整体移除）
- **编排**：`myapp/services/ingest.py` 进程内调用（`run_refresh`/`fetch_all` + 新闻漏斗），**无 subprocess 重入 Django**；AI 关键字/情感分析与飞书推送已从采集链路暂时移除（2026-08-26，待重新设计），需要时手动 `manage.py analyze_hot` / `push_report` / `push_news_digest`
- **入库**：`save_items` 按 `(platform, source_url)` **upsert + 下榜删除** + `HeatSnapshot` 热度快照，保留文章 id 与 AI 分析字段
- **AI 工作台**：`myapp/services/ai_agent/`（LangGraph 图 / 工具注册表 / SSE 流式 / 审批 / 用量）；DeepSeek fast/reason 两档；**类 Claude 写操作审批**（`interrupt()` → SSE `approval_required` → resolve 端点续跑）
- **匿名可用**：AI 端点无登录门槛，未登录落 `guest` 用户作用域（`views._effective_user_id`）；登录可选（个人会话持久化）
- **前端**：App Shell（`MainLayout` 可收起左导航 + 顶栏平台标签 + 左下角设置弹窗）；路由 `/` 热点总览（聚合首页：概览条+跨平台最热+各平台热榜+AI趋势）· `/platform/:slug` 平台页 · `/article/:id` 详情 · `/ai` 工作台 · `/collection` 采集状态；**深色模式** `html[data-theme=dark]` 令牌覆盖（`frontend/src/assets/styles/variables.css`）+ localStorage 持久化
- **结构化字段**：`hot_level`(0/3/5) 与 `ai_summary_type`(platform/cross) 取代 emoji 字符串匹配与 `[Cross]` 前缀协议
- **新库初始化**：`migrate` → `seed_platforms` → `seed_sources` → `createsuperuser`

## 常用命令

```bash
.venv\Scripts\python.exe manage.py fetch_hot [--source slug]          # 抓取热榜（upsert）
.venv\Scripts\python.exe manage.py fetch_news                          # 新闻采集漏斗（news 源 → NewsItem + 每日要闻）
.venv\Scripts\python.exe manage.py news_digest [--push]               # 重跑要闻精筛（不重采），--push 推飞书
.venv\Scripts\python.exe manage.py login_session <slug>               # Playwright 有头登录一次，存 sessions/<slug>.json
.venv\Scripts\python.exe manage.py analyze_hot [--all] [--platform slug]  # AI 分析（--all 含 LLM）
.venv\Scripts\python.exe manage.py seed_platforms                      # 初始化平台（幂等）
.venv\Scripts\python.exe manage.py seed_sources                        # 初始化默认源（幂等）
.venv\Scripts\python.exe manage.py test myapp.tests                    # 167 个测试全部通过
.venv\Scripts\python.exe -X utf8 manage.py shell                       # -X utf8 防 GBK 报错
```

## AI 工作台冒烟（真实 DeepSeek）

```bash
# 需 .env 配 DEEPSEEK_API_KEY；起服务后：
curl -N -H "Authorization: Token <token>" -H "Content-Type: application/json" \
  -X POST http://localhost:8000/api/ai/conversations/1/stream/ \
  -d '{"message":"今天微博最热的话题是什么？","model":"fast"}'
# 观察 assistant_delta / tool / done 事件；写工具（如 push_feishu）触发 approval_required → 批准/拒绝续跑
```

> 未登录（无 token）也可用，会话归属 guest 作用域。Windows 下 curl 传中文 JSON 需用 UTF-8 文件体。

## 文档索引（按需查看）

| 文档 | 内容 |
|------|------|
| [docs/architecture.md](docs/architecture.md) | 架构详解 + 数据模型 + 数据流（含 AI 工作台） |
| [docs/development.md](docs/development.md) | 开发指南：环境、命令、测试、前端交互行为 |
| [docs/data-collection.md](docs/data-collection.md) | 抓取机制、数据源、各平台采集器注意事项 |
| [docs/ai-analysis.md](docs/ai-analysis.md) | AI 分析（jieba 关键词 / 情感 / LLM 摘要） |
| [docs/feishu-integration.md](docs/feishu-integration.md) | 飞书推送（含 lark-cli 的坑与路径解析） |
| [docs/api-reference.md](docs/api-reference.md) | API 端点、trends 结构、AI 工作台端点、前端超时 |
| [docs/fix-history.md](docs/fix-history.md) | 已知问题 & 修复记录 |

## 注意事项

- 环境：Django 6.0.6 + Python 3.13.7 + PostgreSQL 18
- 弱源已移除（2026-08-26）：知乎/头条（反爬/无公开 URL，anysearch 兜底质量差）、油管（youtube.com 被墙）、小红书/央视（无可用源）、兜底（旧关键词源垃圾）。当前热榜仅微博/百度/抖音/B站四平台
- Crawl4AI 复用招投标系统的 Docker 容器（宿主 11237，带 token）；`.env` 需配 `CRAWL4AI_URL=http://localhost:11237` + `CRAWL4AI_TOKEN`、`FIRECRAWL_API_KEY`、`ANYSEARCH_API_KEY`（见 .env.example）；anysearch CLI 默认 `~/.claude/skills/anysearch/scripts/anysearch_cli.py`
- 飞书 Markdown 转 post 格式，不支持表格
- AI 工作台会话持久化用 LangGraph checkpoint-postgres（`checkpoints` 等表自建，不入 migration）
- Windows 编码：用 `.venv\Scripts\python.exe -X utf8`；batch 文件必须 CRLF
- 常用命令与测试详参 [docs/development.md](docs/development.md)
