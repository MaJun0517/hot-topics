# 架构详解

## 概述

多平台热点内容聚合 + AI 分析 + 对话式 AI 工作台 + 飞书推送系统。抓取多平台热点数据（Source 源驱动 + 后端池采集），用 jieba 做关键词提取和情感分析，AI 工作台提供对话式智能体（LangGraph + DeepSeek + SSE + 工具注册 + 类 Claude 写操作审批），通过飞书机器人推送每日速报。前端为 App Shell（左导航 + 顶栏 + 内容区），全站匿名可用，登录可选。

## 技术栈

| 层级 | 技术 |
|------|------|
| 后端 | Django 6.0.6 · DRF · PostgreSQL 18（SQLite 已弃用） |
| 前端 | Vue 3 · Vite · Pinia · Vue Router · axios · ECharts · marked（App Shell 布局） |
| 采集 | 后端池（Crawl4AI · Firecrawl · Agent-Reach · AnySearch · public_api）· ThreadPoolExecutor 并发 |
| AI 分析 | jieba TF-IDF · 词典情感 · DeepSeek LLM |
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
│   ├── models.py          # Platform + HotArticle + Source + HeatSnapshot + AiConversation/AiMessage/AiToolRun/AiUsage/AiApproval
│   ├── views.py           # API 端点（认证、刷新/AI 编排、趋势概览、AI 工作台 REST/SSE）
│   ├── serializers.py     # DRF 序列化器（含 HeatSnapshot 轨迹、AI 会话/消息）
│   ├── urls.py            # API 路由（含 /api/ai/*）
│   ├── services/
│   │   ├── collectors/    # 采集后端池：public_api/agent_reach/anysearch/crawl4ai/firecrawl + hotlist_parsers
│   │   ├── ai_agent/      # AI 工作台：agent_graph / tool_registry / tools / chart / report / streaming / repo / deepseek / cost
│   │   ├── ingest.py      # 编排层：fetch_all / analyze_all / run_refresh
│   │   ├── feishu.py      # 飞书推送
│   │   ├── ai.py          # jieba + 情感 + LLM（配置读 settings）
│   │   └── trends.py      # 趋势概览聚合（views 薄包装调用）
│   └── management/commands/
│       ├── fetch_hot.py   # 薄包装 → ingest.fetch_all()
│       ├── analyze_hot.py # 薄包装 → ingest.analyze_all()
│       ├── seed_platforms.py # 幂等初始化平台
│       └── seed_sources.py # 幂等初始化默认源
└── frontend/              # Vue 3 + Vite（dev 端口 5175）
    └── src/
        ├── components/MainLayout.vue  # App Shell（可收起左导航 + 顶栏 + 设置弹窗）
        ├── components/chat/           # AI 工作台聊天组件（深潜/统计/回合尾部/详情·编排日志/工具卡/审批卡/图表/报告）
        ├── components/StatsStrip.vue  # 首页数据概览条
        ├── views/                     # HomeView（聚合首页）/ PlatformView / DetailView / WorkbenchView / CollectionView
        └── api/                       # index.js（通用）+ ai.js（AI + SSE 流式客户端）
```

## 服务层职责

| 模块 | 职责 | 关键点 |
|------|------|--------|
| `collectors/` | 数据采集 | 后端池（agent_reach/anysearch/crawl4ai/firecrawl），按 `Source.backend_chain` 经 `run_source` 路由，统一返回 `CollectedItem`；加源零侵入 |
| `ingest.py` | 编排 | `fetch_all` / `analyze_all` / `run_refresh` 纯函数，API 视图进程内调用（无 subprocess 重入），为后台任务/定时采集预留边界 |
| `feishu.py` | 推送 | 速报渲染 + lark-cli 路径探测 + 发送；`FEISHU_USER_ID` 从 settings 读 |
| `ai.py` | 分析 | 关键词/情感/LLM；LLM 配置统一读 `settings.AI_LLM_*`（单一配置源） |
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

### AI 工作台（5 表）

| 模型 | 说明 |
|------|------|
| `AiConversation` | 会话（user FK、title、model 档位 fast/reason） |
| `AiMessage` | 消息（role user/assistant/tool/system、content、tool_calls/tool_results/extra JSON） |
| `AiToolRun` | 工具运行（tool_name、arguments/result JSON、status、latency_ms） |
| `AiUsage` | LLM 用量（input/output/total/cache_read_tokens） |
| `AiApproval` | 写操作审批（status pending/approved/rejected，`_tool_call_id` 幂等键） |

## 关键数据流

**一键刷新**（前端 🔄 → `POST /api/refresh/`）：
```
ingest.run_refresh()  # 进程内
 ├─ fetch_all()    → 所有启用源并发抓取（Source 驱动） → save_items(upsert + 下榜删除 + HeatSnapshot)
 ├─ analyze_all()  → jieba 关键词/情感 → 文章级落库
 │                  └─ with_llm=True → 平台摘要 + 跨平台洞察（ai_summary_type 区分）
 └─ feishu.push_report() → Markdown → node.exe 调 lark-cli → 飞书
```

**日常浏览**（GET）：`/api/platforms/`、`/api/articles/`（过滤/搜索/排序/分页）、`/api/trends/`（关键词云 + 情感分布 + LLM 摘要 + Top5）。
