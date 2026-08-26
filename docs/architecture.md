# 架构详解

## 概述

多平台热点聚合 + 官方权威新闻 + 对话式 AI 工作台系统。抓取多平台热点数据（Source 源驱动 + 后端池采集），平台按 `Platform.category`(hot/news) 分流：**热榜模块**（微博/百度/抖音/B站）写 HotArticle，**新闻模块**（央视/凤凰/联合早报/财新官方源）经采集漏斗写 NewsItem + 每日要闻。AI 工作台提供对话式智能体（LangGraph + DeepSeek + SSE + 工具注册 + 类 Claude 写操作审批）。前端为 App Shell（左导航 + 顶栏 + 内容区），全站匿名可用，登录可选。

> AI 关键字/情感分析与飞书推送已从采集链路暂时移除（2026-08-26，待重新设计），一键采集只管抓取。

## 技术栈

| 层级 | 技术 |
|------|------|
| 后端 | Django 6.0.6 · DRF · PostgreSQL 18（SQLite 已弃用） |
| 前端 | Vue 3 · Vite · Pinia · Vue Router · axios · ECharts · marked（App Shell 布局） |
| 采集 | 后端池（public_api · Crawl4AI · Firecrawl · Playwright · RSSHub · Agent-Reach · AnySearch）· ThreadPoolExecutor 并发 |
| 新闻 | RSSHub 自托管（docker）· `services/news.py` 采集漏斗 |
| AI 工作台 | LangGraph · langchain-openai · SSE · checkpoint-postgres |
| 集成 | lark-cli（node.exe 直调）· 飞书 |

## 目录结构

```
hot-topics/
├── start.bat              # 一键启动脚本
├── .env                   # 全部配置（SECRET_KEY, DATABASE_URL, AI_LLM_*, FEISHU_USER_ID, CORS_ORIGINS）
├── db.sqlite3             # 【遗留】迁移前 SQLite 库，现用 PostgreSQL 18
├── myproject/
│   ├── settings.py        # django-environ 从 .env 读配置；DATABASES = env.db()
│   └── urls.py            # 根路由（/ → 5175, /admin/, /api/）
├── myapp/
│   ├── models.py          # Platform + HotArticle + Source + HeatSnapshot + NewsItem + AiConversation/AiMessage/AiToolRun/AiUsage/AiApproval
│   ├── views.py           # API 端点（认证、刷新编排、新闻 API、趋势概览、AI 工作台 REST/SSE）
│   ├── serializers.py     # DRF 序列化器（含 HeatSnapshot 轨迹、NewsItem、AI 会话/消息）
│   ├── urls.py            # API 路由（含 /api/news/*、/api/ai/*）
│   ├── services/
│   │   ├── collectors/    # 采集后端池：public_api/agent_reach/anysearch/crawl4ai/firecrawl/playwright/rsshub + hotlist_parsers
│   │   ├── news.py        # 新闻采集漏斗：采集→硬过滤→去重→借热度→聚类→AI精筛→每日要闻
│   │   ├── ai_agent/      # AI 工作台：agent_graph / tool_registry / tools / chart / report / streaming / repo / deepseek / cost
│   │   ├── ingest.py      # 编排层：fetch_all / analyze_all(手动) / run_refresh
│   │   ├── feishu.py      # 飞书推送（暂不自动触发）
│   │   ├── ai.py          # jieba + 情感 + LLM（配置读 settings；采集链路暂不使用）
│   │   └── trends.py      # 趋势概览聚合（views 薄包装调用）
│   └── management/commands/
│       ├── fetch_hot.py   # 薄包装 → ingest.fetch_all()
│       ├── fetch_news.py  # 薄包装 → news.run_news_funnel()
│       ├── news_digest.py # 重跑要闻精筛（不重采）
│       ├── login_session.py # Playwright 有头登录保存会话
│       ├── analyze_hot.py # 手动 AI 分析 → ingest.analyze_all()
│       ├── seed_platforms.py # 幂等初始化平台
│       └── seed_sources.py # 幂等初始化默认源
└── frontend/              # Vue 3 + Vite（dev 端口 5175）
    └── src/
        ├── components/MainLayout.vue  # App Shell（可收起左导航 + 顶栏 + 设置弹窗）
        ├── components/chat/           # AI 工作台聊天组件（深潜/统计/回合尾部/详情·编排日志/工具卡/审批卡/图表/报告）
        ├── components/StatsStrip.vue  # 首页数据概览条
        ├── views/                     # HomeView（聚合首页）/ PlatformView / NewsView / DetailView / WorkbenchView / CollectionView
        └── api/                       # index.js（通用，含新闻）+ ai.js（AI + SSE 流式客户端）
```

## 服务层职责

| 模块 | 职责 | 关键点 |
|------|------|--------|
| `collectors/` | 数据采集 | 后端池（public_api/agent_reach/anysearch/crawl4ai/firecrawl/playwright/rsshub），按 `Source.backend_chain` 经 `run_source` 路由，统一返回 `CollectedItem`；加源零侵入 |
| `news.py` | 新闻漏斗 | `collect_news_items` → `hard_filter`（含 AI 企业产品过滤）→ `dedup` → `borrow_heat` → `cluster` → `ai_select`（LLM 打分 cap 40，每分类独立取候选）→ `save_news_items`；每日要闻按分类 Top N |
| `ingest.py` | 编排 | `fetch_all`（热榜并发抓取）/ `run_refresh`（= fetch_all + news 漏斗，无分析/推送）；`analyze_all` 仅手动 |
| `feishu.py` | 推送 | 速报/要闻渲染 + lark-cli 发送；**暂不自动触发**（`push_report`/`push_news_digest` 可手动） |
| `ai.py` | 分析 | 关键词/情感/LLM；LLM 配置统一读 `settings.AI_LLM_*`；**采集链路暂不使用**（待重新设计） |
| `ai_agent/` | AI 工作台 | LangGraph 图（`agent_graph.py`）+ 工具注册表（11 工具，`tool_registry.py`）+ SSE 流式（`streaming.py`，队列+线程）+ 会话/消息/用量仓储（`repo.py`）+ DeepSeek 封装（`deepseek.py`）+ 图表（`chart.py`）+ 报告导出（`report.py`）+ 成本（`cost.py`） |
| `trends.py` | 趋势聚合 | `trend_overview(platform)` 从 views 抽取，供 API 与 AI 工具共用 |

## AI 工作台

- **数据流**：前端 `POST /api/ai/conversations/:id/stream/`（SSE）→ `streaming.py` 起线程跑 `asyncio.run`（SelectorEventLoop，Windows 兼容）→ LangGraph 图（DeepSeek fast/reason + 工具循环 + 上下文压缩）→ 事件 `assistant_delta / tool（含 chart/report 字段）/ approval_required / done / error`；`done` 携带本轮 `usage / tool_rounds / cost` 供前端统计行展示。
- **类 Claude 审批**：写工具（`trigger_refresh`/`push_feishu`/`export_report`）走 `interrupt()`，发 `approval_required` 事件 → 前端批准/拒绝 → `POST /api/ai/approvals/:id/resolve/` 续跑；审批幂等按 `_tool_call_id` 去重。
- **匿名可用**：AI 端点无 `IsAuthenticated`，`_effective_user_id()` 对未登录落到 `guest` 用户作用域。
- **会话持久化**：LangGraph checkpoint-postgres（`checkpoints`/`checkpoint_blobs`/`checkpoint_writes` 自建），thread_id = conversation_id；每请求独立事件循环 + 每循环连接（`close_loop_graph` 请求结束即关）。

## 数据模型

### Platform（平台）
| 字段 | 类型 | 说明 |
|------|------|------|
| name | CharField(50) | 显示名，如"抖音" |
| slug | SlugField | URL 标识，如 `douyin` |
| color | CharField(7) | 主题色 #xxxxxx |
| icon | CharField(10) | emoji 图标 |
| display_type | ranked/feed | 展示类型 |
| sort_order | IntegerField | 排序 |
| is_active | BooleanField | 是否启用抓取 |

### HotArticle（热点文章）
| 字段 | 类型 | 说明 |
|------|------|------|
| title | CharField(200) | 标题 |
| source_url | URLField | 原文链接（与 platform 组合为 upsert 去重键） |
| platform | FK→Platform | 所属平台 |
| heat_score | IntegerField | 热度值 |
| hot_level | IntegerField | 热度等级（0普通/3热/5爆），结构化替代 emoji 文本判断 |
| summary | TextField | 摘要 |
| cover_image | URLField | 封面图 |
| ai_keywords | JSONField(list) | AI 关键词（每篇最多 8 个） |
| ai_sentiment | CharField(10) | positive/negative/neutral |
| ai_summary | TextField | LLM 趋势摘要 |
| ai_summary_type | CharField(20) | 摘要类型（platform/cross），替代 `[Cross]` 前缀协议 |
| ai_analyzed_at | DateTimeField | AI 分析时间 |

### NewsItem（新闻/资讯）
| 字段 | 类型 | 说明 |
|------|------|------|
| title | CharField(300) | 标题 |
| source_url | URLField(500) | 原文链接（唯一，upsert 去重键） |
| source_name | CharField(100) | 来源名（央视新闻/凤凰网/…） |
| category | CharField(10) | 新闻分类（official/tech） |
| heat_score | IntegerField | 借热度（匹配热榜标题的代理信号） |
| ai_importance | IntegerField | AI 重要度（1-10，LLM/启发式） |
| ai_summary / ai_reason | TextField | AI 摘要 / 入选理由 |
| cluster_key / cluster_size | Char/Int | 聚类键 / 同事件篇数 |
| is_digest | BooleanField | 是否入选今日要闻 |
| published_at / first_seen_at | DateTime | 发布时间 / 首次收录 |

### AI 工作台（5 表）

| 模型 | 说明 |
|------|------|
| `AiConversation` | 会话（user FK、title、model 档位 fast/reason） |
| `AiMessage` | 消息（role user/assistant/tool/system、content、tool_calls/tool_results/extra JSON） |
| `AiToolRun` | 工具运行（tool_name、arguments/result JSON、status、latency_ms） |
| `AiUsage` | LLM 用量（input/output/total/cache_read_tokens） |
| `AiApproval` | 写操作审批（status pending/approved/rejected，`_tool_call_id` 幂等键） |

## 关键数据流

**一键采集**（前端 🔄 → `POST /api/refresh/`）：
```
ingest.run_refresh()  # 进程内，只管采集
 ├─ fetch_all()    → 热榜源（微博/百度/抖音/B站）并发抓取 → save_items(upsert + 下榜删除 + HeatSnapshot)
 └─ run_news_funnel() → 官方新闻源 → NewsItem + 每日要闻（硬过滤/去重/借热度/聚类/AI精筛）
```
> AI 关键字/情感分析与飞书推送已暂移出采集链路；需要时手动 `analyze_hot` / `push_report`。

**日常浏览**（GET）：`/api/platforms/`、`/api/articles/`（过滤/搜索/排序/分页）、`/api/news/` + `/api/news/digest/`（资讯流/每日要闻）、`/api/trends/`（关键词云 + 情感分布 + LLM 摘要 + Top5）。
