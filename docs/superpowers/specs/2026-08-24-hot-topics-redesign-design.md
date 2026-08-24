# 热点平台 v2 重设计 — 设计文档

日期：2026-08-24 · 状态：待评审

## 1. 概述与产品定位

**定位**：面向**网络内容创作者**的热点雷达 —— 及时、准确、完整地聚合多平台热点，借助 AI 整理数据并给出**内容创作选题建议**，集成飞书推送选题简报。

核心价值排序：**数据采集的及时性 / 准确性 / 完整性** 是根基；AI 在其上整理、提炼、建议；飞书把结果送达创作者。

**三块子系统**（相互依赖，分三期交付）：

| # | 子系统 | 本质 |
|---|--------|------|
| 1 | 数据采集层改造 | 手写抓取器 → 四工具后端池（Agent-Reach / AnySearch / Crawl4AI / Firecrawl）+ 统一适配层 + 趋势轨迹 |
| 2 | AI 工作台 | 对话式 Agent（LangGraph + DeepSeek + SSE + 工具注册 + 用量记账），含通用选题建议 |
| 3 | 前端 UI 重设计 | App Shell 布局 + 白底冷色设计令牌 + 四个页面 |

## 2. 成功标准

- **及时**：热榜数据可随时手动一键刷新；趋势轨迹能识别「新上榜 / 快速升温」话题，捕捉上升窗口。
- **准确**：源可校验、热度归一统一、数据质量分级；质量不稳定的后端（Agent-Reach / AnySearch）作为回退而非唯一来源。
- **完整**：覆盖中文热榜（微博/百度/头条/知乎）+ 扩平台（B站/YouTube/RSS）+ 关键词兜底。
- **AI 有效**：选题建议可操作（上升话题 + 角度），报告可导出，飞书推送选题简报。
- **可用**：App Shell 内容型 UI，移动端友好，AI 工作台交互参考招投标系统。

## 3. 分期与推进顺序

设计顺序 UI 先行（视觉已定），**实施顺序按依赖排序**（AI 工作台界面要接 P2 的 SSE 接口）：

| 期 | 内容 | 依赖 | 验收 |
|----|------|------|------|
| **P1 采集层** | 后端池 + 源配置 + 归一化 + 限速/重试 + 趋势轨迹 + 手动刷新 | 无 | 手动刷新产出高质量数据（质量合格门槛见 §10） |
| **P2 AI 工作台** | LangGraph Agent + SSE + 工具注册 + 用量 + 选题建议 | P1 | 对话可查热点/生成图表/导出报告/推飞书 |
| **P3 前端** | App Shell + 4 页面 + 设计令牌 + AI 工作台界面 | P1/P2 接口契约 | 视觉对齐已确认方向，功能全通 |

**刷新策略**：P1 起**仅手动触发**；数据质量达标后引入**周期任务**（per-source `interval` 字段预留，首版不启用，参照招投标系统 `COLLECT_INTERVAL_MINUTES=0` 阶段做法）。

> 本规格为产品级设计文档；**实施计划（writing-plans）将按 P1/P2/P3 分拆为多份**，每份一个计划-实施周期，避免单份计划过大。

## 4. 现状与参考

- **现状**：Django 6 + DRF + PostgreSQL 18；`myapp/services/scrapers/` 6 个手写 HTTP 抓取器注册进 `SCRAPER_REGISTRY`（抖音/微博/头条/小红书/央视/油管）；油管靠 AnySearch CLI 兜底；`ingest.py` 进程内编排（`fetch_all` / `analyze_all` / `run_refresh`）；`save_items` 按 `(platform, source_url)` upsert + 下榜删除。
- **参考**：
  - [Agent-Reach](https://github.com/Panniantong/Agent-Reach)：多平台 CLI，多后端路由 + 自动回退，支持 B站/小红书/YouTube/X/RSS/雪球等 15+ 平台。实测定位「快速验证 + 中等精度」，不适合高精度实时全量；小红书搜索成功率约 60%；返回字段不统一需自建适配层；并发需限速。
  - [AnySearch](https://github.com/anysearch-ai/anysearch-skill)：关键词 `batch_search` + `extract` 全文提取（已在本项目与招投标系统接入）。
  - [Crawl4AI](https://github.com/unclecode/crawl4ai)：自托管 LLM 友好抓取，JS 渲染 → 干净 Markdown。
  - [Firecrawl](https://github.com/firecrawl/firecrawl)：云端抓取 API，作兜底。
  - 招投标采集分析系统（仅参考，不改动）：采集链路（多源并行、反爬治理、质量/问题管理）与 AI 工作台（LangGraph + DeepSeek + SSE + 工具分级 + 用量记账 + 对话内图表 + 报告导出）的成熟模式。

## 5. 整体架构与数据流

```
                      前端 Vue 3
               App Shell：左导航 + 顶栏 + 内容区
                   首页·详情·AI工作台·采集状态
                        │ REST + SSE
   ┌────────────────────┴───────────────────┐
   │            Django 6 / DRF               │
   │                                         │
   │  采集层              AI 工作台           │
   │  后端池 + 源配置      LangGraph Agent     │
   │  归一化入库 + 趋势轨迹  SSE + 工具注册 + 用量 │
   └────────┬────────────────────────────────┘
            │
   ┌────────┼───────────┬───────────┬──────────┐
   │Agent-Reach │ AnySearch │ Crawl4AI │ Firecrawl │
   └───────────┴───────────┴───────────┴──────────┘
```

**核心数据流（一键刷新 `run_refresh()`）**：
1. 后端池按 `Source` 并发采集（多后端链路由 + 自动回退，错误隔离）
2. 适配层归一化为 `CollectedItem` → `save_items` upsert + 下榜删除 + 写趋势轨迹
3. AI 分析（jieba 关键词/情感 + LLM 选题/趋势摘要）
4. 飞书推送「今日选题简报」
5. AI 工作台工具直接查库 / 查采集状态，**不重入采集进程**

## 6. 数据采集层（P1）

**职责**：替换 `SCRAPER_REGISTRY` 与 6 个手写抓取器，改为「源配置 → 后端池路由 → 归一化入库」。

### 6.1 数据源模型（新增 `Source` 表）

| 字段 | 类型 | 说明 |
|------|------|------|
| name / slug | str | 显示名 / 标识 |
| source_type | enum | `hotlist_page`（热榜页）/ `agent_reach`（Agent-Reach 平台）/ `keyword_search`（AnySearch）/ `rss` |
| platform | FK → Platform | 前端分组展示用（微博/B站/RSS…） |
| params | JSON | 热榜页 URL、Agent-Reach 平台名、检索词、RSS 地址等 |
| backend_chain | JSON | 后端优先级，如 `["crawl4ai","firecrawl"]` |
| is_active / sort_order / interval | | 启用 / 排序 / 采集间隔（**预留**，周期任务启用后才生效） |

### 6.2 后端池（`myapp/services/collectors/`）

| 后端 | 封装 | 典型用途 |
|------|------|----------|
| `agent_reach.py` | `agent-reach` CLI（pip 安装）→ 归一化 | B站 / YouTube / RSS / 小红书（需 Cookie，可选） |
| `anysearch.py` | 现有 AnySearch CLI：`batch_search` + `extract` | 关键词补充检索 + 全文提取 |
| `crawl4ai.py` | Crawl4AI 自托管渲染 → Markdown | 中文热榜公开页（微博热搜/百度热搜/头条热榜/知乎热榜） |
| `firecrawl.py` | Firecrawl 云 API | 热榜页/详情页兜底 |

- **统一接口**：每后端实现 `fetch(source) -> list[CollectedItem]`；`CollectedItem{platform, title, content, heat_score, url, published_at, hot_level}`（对齐 Agent-Reach 实测结论的「统一适配层」）。
- **路由与回退**：按 `source.backend_chain` 依次尝试，主后端失败 / 空结果自动降级下一后端；单源失败不拖垮整轮。
- **热度归一**：热榜页解析热度数字 → `heat_score`；Agent-Reach engagement 字段 → `heat_score`；RSS/关键词无热度填 0。
- **限速与健壮性**：每后端最小间隔 + 随机抖动、指数退避重试、超时上限、数据质量分级标记（稳定源 vs 回退源）。

### 6.3 趋势轨迹（内容创作者核心需求）

- `HotArticle` 新增 `first_seen_at`（首次上榜时间）。
- 新增 `HeatSnapshot` 表（FK→HotArticle + heat + captured_at，unique(article, captured_at)）：每次刷新记录热度快照，支持 SQL 查询全库上升话题与详情页热度轨迹。
- **上升话题识别**：基于「新上榜（first_seen 近）+ 热度快速升温」计算上升信号，供首页「🔥 上升话题」区块、AI 选题建议、飞书简报使用。

### 6.4 默认源集

- **热榜页**（Crawl4AI/Firecrawl）：微博热搜、百度热搜、头条热榜、知乎热榜
- **Agent-Reach 扩平台**：B站、YouTube、RSS（零配置优先；小红书需 Cookie 可选）
- **AnySearch 关键词**：少量默认检索词兜底

### 6.5 入库与平台

- `save_items`（upsert + 下榜删除）**保持不变**；`Platform` 保留为展示分组，`seed_platforms` 更新为新平台集（微博/百度/头条/知乎/B站/油管/RSS…）。

## 7. AI 工作台（P2，参照招投标，去审批）

后端在 Django 进程内实现（不引入 FastAPI），复用招投标 LangGraph 模式。

### 7.1 核心组件（`myapp/services/ai_agent/`）

| 模块 | 职责 | 对应参考 |
|------|------|----------|
| `graph.py` | LangGraph 状态图 + 工具循环 + 上下文压缩（软/硬阈值） | agent_graph.py |
| `tool_registry.py` | 工具注册与元数据 | tool_registry.py |
| `tools.py` | 业务工具实现 | tools.py |
| `streaming.py` | SSE 输出、并发锁、Token 记录 | streaming.py |
| `repo.py` | 会话/消息/工具运行/用量仓储 | conversation_repository.py |
| `context.py` | 页面上下文注入（当前趋势注入对话） | context_service.py |

### 7.2 工具集（个人工具 → 去审批，全部自动执行）

| 工具 | 副作用 | 说明 |
|------|--------|------|
| `query_hot_topics` | 只读 | 按平台/时间/热度/上升信号查询热点 |
| `analyze_trends` | 只读 | 跨平台洞察 / 情感分布 / 关键词 / **上升话题与选题建议** |
| `generate_chart` | 只读 | 对话内生成 ECharts JSON（白名单校验防注入） |
| `export_report` | 只读+临时文件 | 导出 Excel/PDF/Word 选题简报 |
| `push_feishu` | 写（外发） | 推送今日选题简报到飞书 |
| `trigger_refresh` | 写（编排） | 触发采集+分析（异步派发，不阻塞 SSE） |
| `get_collection_status` | 只读 | 采集健康 / 最近一轮统计 |

### 7.3 关键机制

- **SSE 流式**：`POST /api/ai/conversations/:id/stream`，Django `StreamingHttpResponse` + 同步生成器跑 agent 循环；事件类型：`assistant_delta / tool_start / tool_end / tool / chart / report / done / error`。
- **模型切换**：`fast`（deepseek-v4-flash）/ `reason`（deepseek-v4-pro），随请求带 `model` 字段，AgentState 持久化到 checkpoint。
- **会话持久化**：PostgreSQL checkpoint（LangGraph checkpoint-postgres，表自建不入 migration）。
- **用量记账**：按模型计 token/成本（峰谷分时价）、日限额、按用户隔离；前端用量页展示。
- **工具调用内联**：`tool` 事件携带 `arguments/result/latency/status`，前端渲染成**内联可折叠卡片**（Claude 式，默认一行，点击展开）。
- **选题建议（通用）**：不按内容领域定制（领域偏好字段**预留**），AI 基于趋势 + 上升信号给通用选题与角度。

### 7.4 数据模型（新增 4 张表）

`AiConversation`（title/model/user）· `AiMessage`（role/content/model/artifacts JSON）· `AiToolRun`（关联消息，参数/结果/耗时/状态）· `AiUsage`（按日按模型 token/成本）。

## 8. 前端（P3）

- **设计令牌**：ui-ux-pro-max `--design-system --persist` 生成 `design-system/hot-topics/MASTER.md` + 页面级覆盖，落地 `tokens.css`。**白底冷色**：主色 `#2563EB`、背景 `#F6F8FB`、卡片 `#FFFFFF`、文字 `#17233D`、AI 点缀 `#7C3AED`、边框 `#E3E9F2`、字体 system-ui/PingFang；组件手写 CSS，无组件库。
- **App Shell**：`MainLayout`（左侧导航 热点浏览/AI工作台/采集状态 + 顶栏 页面标题/刷新/头像 + 内容区）；移动端侧栏折叠。
- **路由**：`/` 首页 · `/article/:id` 详情 · `/ai` 工作台 · `/collection` 采集状态（去掉 about/contact，留 404）。
- **首页**：平台切换 + 热榜列表（排名/热度/爆热标签/情感/关键词）+「🔥 上升话题」区块 + 右侧 AI 洞察卡（紫色点缀）。
- **采集状态页**：后端池源列表 + 每源健康（上次采集/成功失败/条数/耗时）+ 最近一轮统计 + 飞书推送状态。
- **AI 工作台界面**：会话栏（新对话/搜索/相对时间/用量切换）+ 对话流（SSE 流式 + 内联工具卡片 + 对话内图表 + 报告下载）+ 模型切换 + 上下文指示器 + 用量页。
- **详情页**：单篇热点详情 + AI 分析（关键词/情感/摘要/上升轨迹）。

## 9. 飞书集成

- 现有 `feishu.py` 保留，速报渲染升级为**「今日选题简报」**：热点速览 + 上升话题 + AI 选题建议（结构化，非表格 —— 飞书 Markdown 转 post 不支持表格）。
- `push_feishu` 工具与 `run_refresh` 尾部共用推送逻辑。

## 10. 错误处理与测试

### 错误处理
- 后端池：单源失败不拖垮整轮；每后端超时上限、指数退避重试、最小间隔 + 随机抖动限速；失败源记录到状态页可重试。
- SSE：前端 `AbortController` 取消、流中断就地提示、错误事件内联到对话。
- 报告导出：临时文件防路径穿越 + 自动清理。
- **数据质量门槛**（引入周期任务前需达标）：热榜页源连续 5 轮解析成功率 ≥ 90%、热度字段填充率 ≥ 90%、无「频繁访问/被封」记录；达标后在采集状态页提示可启用周期任务。

### 测试
- 采集层：每后端归一化单测（热榜页解析、Agent-Reach 字段映射、AnySearch 解析）、路由/回退顺序、限速。
- 入库：现有 40 个测试改为源模型驱动，`save_items` 行为断言不变。
- AI Agent：工具注册、图表 JSON 白名单校验、报告导出安全、用量记账（峰谷时价）、上下文压缩触发、选题建议输出结构。
- 前端：工具卡片折叠 / SSE 事件处理组件测试。

## 11. 开放问题 / 后续

- 热榜页具体解析规则（微博/百度/头条/知乎）随 P1 验证细化。
- 小红书（需 Cookie）/ X（需 Cookie）是否接入 —— P1 默认不接，预留。
- 周期任务调度器选型（Django 定时 / APScheduler / 系统计划任务）在数据质量达标后定。
- 领域偏好字段预留，后续可选接入选题定制。

## 12. 交付清单（分期）

- **P1**：`Source` 模型 + 迁移；`collectors/` 四后端 + 路由回退 + 限速重试；热榜页解析器；`CollectedItem` 归一化；`first_seen_at` + 上升话题识别；`seed_platforms` 新平台集；手动刷新入口；采集状态聚合端点；质量统计与门槛判断。
- **P2**：`ai_agent/` 六模块；4 张新表 + 迁移；SSE 流式端点；7 个工具；图表/报告/飞书/刷新；用量记账 + 限额；通用选题建议。
- **P3**：设计令牌 + App Shell；四页面；AI 工作台前端（SSE 渲染/工具卡片/用量）；采集状态页；移动端适配。
