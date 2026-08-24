# CLAUDE.md

每日热点平台 — 多平台热点聚合 + AI 分析 + 飞书推送。后端 Django 6 + DRF + PostgreSQL 18，前端 Vue 3 + Vite。

## 快速启动

```bash
start.bat   # 或手动：manage.py runserver 0.0.0.0:8000 + cd frontend && npm run dev
```

访问：前端 `http://localhost:5175` · API `http://localhost:8000/api/` · 后台 `http://localhost:8000/admin/`

## 关键事实（改代码前必读）

- **端口**：前端 **5175**（不是 5173，与其它项目冲突）、后端 8000
- **数据库**：PostgreSQL 18，独立库/账号 `hot_topics`，`DATABASE_URL` 在 `.env`（未入库）
- **配置**：一律走 `.env`（SECRET_KEY / DATABASE_URL / AI_LLM_* / FEISHU_USER_ID / CORS_ORIGINS），源码无硬编码凭据
- **采集**：`myapp/services/collectors/` 后端池（public_api / crawl4ai / firecrawl / agent_reach / anysearch）+ `Source` 模型 + `run_source` 按后端链路由，统一返回 `CollectedItem`；加源零侵入
- **当前可用源**（seed_sources 默认）：微博/B站走 `public_api`（公开 JSON API），百度走 `crawl4ai`（容器渲染 + 真实解析器）；知乎/头条/油管/关键词兜底**暂缓停用**（被反爬 / 无公开源 / 网络受限，见 fix-history）
- **编排**：`myapp/services/ingest.py` 进程内调用（`run_refresh`/`fetch_all`/`analyze_all`），**无 subprocess 重入 Django**；API/命令/未来定时任务共用
- **入库**：`save_items` 按 `(platform, source_url)` **upsert + 下榜删除**，保留文章 id 与 AI 分析字段
- **结构化字段**：`hot_level`(0/3/5) 与 `ai_summary_type`(platform/cross) 取代 emoji 字符串匹配与 `[Cross]` 前缀协议
- **新库初始化**：`migrate` → `seed_platforms` → `seed_sources` → `createsuperuser`

## 常用命令

```bash
.venv\Scripts\python.exe manage.py fetch_hot [--source slug]          # 抓取（upsert）
.venv\Scripts\python.exe manage.py analyze_hot [--all] [--platform slug]  # AI 分析（--all 含 LLM）
.venv\Scripts\python.exe manage.py seed_platforms                      # 初始化平台（幂等）
.venv\Scripts\python.exe manage.py seed_sources                        # 初始化默认源（幂等）
.venv\Scripts\python.exe manage.py test myapp.tests                    # 66 个测试
.venv\Scripts\python.exe -X utf8 manage.py shell                       # -X utf8 防 GBK 报错
```

## 文档索引（按需查看）

| 文档 | 内容 |
|------|------|
| [docs/architecture.md](docs/architecture.md) | 架构详解 + 数据模型 + 数据流 |
| [docs/development.md](docs/development.md) | 开发指南：环境、命令、测试、前端交互行为 |
| [docs/data-collection.md](docs/data-collection.md) | 抓取机制、数据源、各平台采集器注意事项 |
| [docs/ai-analysis.md](docs/ai-analysis.md) | AI 分析（jieba 关键词 / 情感 / LLM 摘要） |
| [docs/feishu-integration.md](docs/feishu-integration.md) | 飞书推送（含 lark-cli 的坑与路径解析） |
| [docs/api-reference.md](docs/api-reference.md) | API 端点、trends 结构、前端超时配置 |
| [docs/fix-history.md](docs/fix-history.md) | 已知问题 & 修复记录 |

## 注意事项

- 环境：Django 6.0.6 + Python 3.13.7 + PostgreSQL 18
- 油管/知乎/头条/关键词兜底源暂缓停用（youtube.com 网络受限、知乎 API/渲染被挡、头条无公开 URL、AnySearch 兜底数据垃圾）
- Crawl4AI 复用招投标系统的 Docker 容器（宿主 11237，带 token）；`.env` 需配 `CRAWL4AI_URL=http://localhost:11237` + `CRAWL4AI_TOKEN`、`FIRECRAWL_API_KEY`、`ANYSEARCH_API_KEY`（见 .env.example）
- 飞书 Markdown 转 post 格式，不支持表格
- Windows 编码：用 `.venv\Scripts\python.exe -X utf8`；batch 文件必须 CRLF
- 常用命令与测试详参 [docs/development.md](docs/development.md)
