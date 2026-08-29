# CLAUDE.md

热点资讯平台 — 多平台热点聚合 + 官方权威新闻 + AI 分析 + 对话式 AI 工作台 + 飞书推送/对话 bot。后端 Django 6 + DRF + PostgreSQL 18，前端 Vue 3 + Vite（App Shell）。P1 采集层 / P2 AI 工作台后端 / P3 前端重构 / P4 资讯平台化改造均已交付。

## 快速启动

```bash
start.bat   # 或手动：manage.py runserver 0.0.0.0:8000 + cd frontend && npm run dev
```

访问：前端 `http://localhost:5175` · API `http://localhost:8000/api/` · 后台 `http://localhost:8000/admin/`

## 关键事实（改代码前必读）

- **端口**：前端 **5175**（不是 5173，与其它项目冲突）、后端 8000
- **数据库**：PostgreSQL 18，独立库/账号 `hot_topics`，`DATABASE_URL` 在 `.env`（未入库）
- **配置**：一律走 `.env`（SECRET_KEY / DATABASE_URL / DEEPSEEK_* / FEISHU_USER_ID / CORS_ORIGINS），源码无硬编码凭据
- **采集**：`myapp/services/collectors/` 后端池（public_api / crawl4ai / agent_reach / anysearch / **rsshub** / **playwright**）+ `Source` 模型 + `run_source` 按后端链路由，统一返回 `CollectedItem`；加源零侵入。限速（`COLLECT_MIN_INTERVAL_SECONDS` 每后端限速）与并发（`COLLECT_MAX_WORKERS`）均已接线
- **双模块**：平台按 `Platform.category`（hot/news）分流——**热榜模块**（微博/百度/抖音/B站）写 `HotArticle`；**新闻模块**（news 分类源）写独立 `NewsItem` 表 + 资讯流（`myapp/services/news.py` 漏斗：硬过滤→去重→借热度→聚类→AI精筛，LLM 只打候选集 cap 40；`is_digest` 标记每日要闻；新闻只保留**官方权威**，科技板块已移除——与抖音热榜覆盖重叠）
- **当前可用源**（seed_sources 默认）：
  - HOT：微博/B站 → `public_api`；百度 → `crawl4ai`→`anysearch`；抖音 → `playwright`(intercept 截热榜 XHR，实测 51 条，**采集时勿挂代理/梯子**，字段已适配 `word_list`；置顶项 `word_type=14` 无热度，标记 `is_pinned` 置顶展示)→`crawl4ai`(渲染兜底，wait_for=8000 等 XHR 进 DOM，markdown 结构已适配；firecrawl 已从热榜链移除——2026-08 欠费)（弱源知乎/头条/油管及无源平台已移除）
  - NEWS：**官方权威**（央视/凤凰/联合早报/财新，rsshub 路由实测可用；科技/AI企业/GitHub 板块已整体移除）
- **编排**：`myapp/services/ingest.py` 进程内调用（`run_refresh`/`fetch_all` + 新闻漏斗），**无 subprocess 重入 Django**；**AI 分析与采集同链路**（`run_refresh()` 采集→新闻漏斗→自动 `run_analysis()`+`save_snapshot()`，LLM 失败降级不阻塞）+ 首页手动「重新分析」（`AI_ANALYSIS_FRESH_MINUTES` 新鲜度由后端维护、前端不再展示过期横幅，AI 面板页脚显示「数据采集于 X」），`services/analysis.py` + `TrendAnalysis` 快照 + `/api/ai-analysis/`、`/api/ai-analysis/run/`、`/api/refresh/` 透传 `analysis`，LLM 统一 DeepSeek 单链路（`ai_agent/llm.py`）
- **飞书推送**（`myapp/services/feishu.py`）：**直连飞书 OpenAPI**（`FEISHU_APP_ID`+`FEISHU_APP_SECRET` 换 tenant_access_token，bot 身份，不依赖 lark-cli）；默认发 **Card 2.0 交互卡片**，可回退 Markdown（转 post）。**模板**（单列）：①热点卡=热点 AI 分析（`_hot_insight_lines`）+ 全平台热度 Top10（注明 `[平台]`）；②新闻卡=新闻 AI 分析（`_news_insight_lines`）+ 每新闻来源前 3 条（近 72h 全部新闻，非 digest 过滤）。两卡 AI 分析取 `trend_insight` 的 `hot`/`news` 分别展示，不重复。接收人 user（`FEISHU_USER_ID`）/chat（`FEISHU_CHAT_ID`）+ 显式指定；统一入口 `do_push(...)` 构建→发送→落 `PushRecord`（失败也落库）；端点 `/api/feishu/push|history|preview/`（preview 用 `fmt`，`format` 会被 DRF 当内容协商后缀）；AI 工具 `push_feishu(report_type, recipient, recipient_type)`。**⚠️ open_id 语境坑**：`FEISHU_USER_ID` 必须是**本应用语境** open_id（用该应用 tenant token 调 `GET /contact/v3/users/<union_id>?user_id_type=union_id` 反查；`lark-cli auth status` 返回的是 lark-cli 登录态语境，bot 发送报 `open_id cross app`）
- **飞书对话中继**（`manage.py feishu_chat` 长驻）：bot 收私聊消息 → AI 工作台 agent → 回发。收消息走 lark-cli 子进程 `event consume im.message.receive_v1 --as bot --profile FEISHU_CHAT_PROFILE`（**named profile 与本机另一项目隔离**，NDJSON stdout + stderr ready 标记，stdin 须保持打开）；`services/feishu_chat.py`：open_id→`feishu_<open_id>` User→一人一 AiConversation（多轮靠 checkpoint）；`run_agent_reply` 拼 `assistant_delta`，confirm_write 工具按 `FEISHU_CHAT_WRITE_POLICY`（默认 reject）自动处理并续跑；回发 `feishu.send_text`（不落 PushRecord）；每轮消息后 `close_db_connections()` 清线程池连接
- **入库**：`save_items` 按 `(platform, source_url)` **upsert + 下榜删除** + `HeatSnapshot` 热度快照，保留文章 id 与 AI 分析字段
- **AI 工作台**：`myapp/services/ai_agent/`（LangGraph 图 / 工具注册表 / SSE 流式 / 审批 / 用量）；DeepSeek fast/reason 两档；**类 Claude 写操作审批**（`interrupt()` → SSE `approval_required` → resolve 端点续跑）；**停止生成**（`POST /api/ai/conversations/<id>/cancel/` 置 `_cancel_flags`，SSE 循环每 chunk 检查中断）；`agent_node` 调 LLM 前 `_strip_dangling_tool_calls` 自愈（按调用粒度清洗停止/中断残留的悬空 tool_call，防 DeepSeek 400）；**工具健壮性**（`_safe_sort` sort 白名单兜底 / `_cap_page_size` 上限 100 / 网络错误捕获 / **源级时效**：`last_collected_at` 取 `Source.last_collected_at` 不随过滤子集变化 + System 第 7 条时效规则）；**安全加固**（`_validate_url` SSRF 校验：拒回环/内网/metadata + DNS 核对；风险表 **fail-closed** 默认 `confirm_write`；外部数据 `_untrusted` 标记 + 不可信前缀防注入；读工具 `asyncio.wait_for` 超时 `AI_TOOL_TIMEOUT_SECONDS`、写工具不设；取消经 `is_cancelled` 门控跳过未执行工具；同轮读工具 `asyncio.gather` 并行、写工具串行）；**费用** `cost.py` 按 DeepSeek 官方价（`AI_MODEL_COST_JSON` 存空闲价，工作日 9-12/14-18 高峰 ×2）；**上下文窗口** `/api/ai/conversations/<id>/context/`（1M 窗口占用）
- **匿名可用**：AI 端点无登录门槛，未登录落 `guest` 用户作用域（`views._effective_user_id`）；登录可选（个人会话持久化）
- **前端**：App Shell（`MainLayout` 可收起左导航 + 左下角设置弹窗；**无顶栏**，页面标题/平台分类都在侧栏，「平台」分组点开对应热榜窗口）；**桌面端专用**（无移动端代码）；路由 `/` 总览（**5 统计卡置顶** + AI 分析侧栏 300px（**分点解读**：共同焦点/平台差异/值得关注/新闻，行内标签 14px，前端 `condense()` 按句截断 ≤80 字；**关键词标签云**（jieba 本地生成）；**上升话题 Top3**（排名+标题+热度）；情感环形图已移除（`DonutChart.vue` 保留未引用）） + 各平台热榜 2×2 Top8 + 新闻来源卡片 Top8；两栏等高、内容贴滚动条右缘、原生滚动条）· `/news/:id` 详情 · `/ai` 工作台 · `/collection` 采集状态；**无平台页/热点详情页/要闻列表页**——点平台卡片头或侧栏平台项开**平台热榜窗口**（`PlatformModal`+`stores/platformModal.js`，Top100，**多开可拖动**，单击条目直达原文）；点新闻来源卡片头开**新闻弹窗**（`NewsModal`+`stores/newsModal.js`，Top50，单击进详情）；统计卡「采集时间(≤1h 绿/1-3h 橙/>3h 红)/峰值热度/今日新增/在榜热点/接入平台·源正常(5·8 横排)」；AI 面板页脚显示「数据采集于 X」；一键采集用 toast + `utils/refreshBus.js` 后台刷新；图标 lucide（`utils/platformIcons.js` slug→组件映射）；**深色模式** `html[data-theme=dark]` 令牌覆盖 + localStorage
  - **AI 工作台 UI**：悬浮对话卡（无分界线，双阴影）+ 会话栏固定 260px（**不可收起**，无收起按钮）；空会话居中标题/快捷 chips + 输入框轮换提示（8s 淡入淡出）+ 输入框悬浮在消息列上方；工具卡**默认折叠**（一行工具名+状态）；右侧详情栏（用量瓷砖 / 缓存命中率 / 上下文窗口进度条 / 累计费用）；发送自动建会话；**token 级流式**（后端 `stream_mode=['messages','values']` 逐 token 推 `assistant_delta`，`step_end` 标记步边界；前端 delta 追加、markdown 直出，无打字机）+ 停止生成；发送后强制滚底
- **语义检索**（pgvector）：`sentence-transformers` 本地 bge-small-zh-v1.5（512 维，惰性单例 + 模块级锁，未装 `model_available()` 降级）；HotArticle/NewsItem 各带 `embedding VectorField(512)` + `embedding_model`（换 bge-m3 需重嵌）+ HNSW 索引；`services/embeddings.py`（`model_available/embed_text/embed_batch/embed_missing`）+ `services/semantic.py`（`semantic_search`，自带时效助手防循环导入）；`semantic_search` 工具（read）+ `/api/search/semantic/` 端点 + 首页「选题相似推荐」卡；`fetch_all`/`run_news_funnel` 末尾 best-effort 增量嵌入（`embed_pending()`，覆盖 run_refresh/fetch_hot/fetch_news 三个采集入口，`EMBED_BACKFILL_CAP` 限批，不阻塞采集）；**已就绪**（2026-08-29 实测：PG18 `vector 0.8.6` 扩展已装、`sentence-transformers` 已安装、HotArticle/NewsItem 向量已全量回填）；仅**新库初始化**时才需装扩展（≥0.8，非 trusted，`hot_topics` 需建扩展权限）+ `pip install -r requirements-embeddings.txt` + `embed_content` 回填
- **结构化字段**：`hot_level`(0/3/5)、`is_pinned`(置顶项排队首，其余热度排序不变，前端显示「置顶」徽章) 与 `ai_summary_type`(platform/cross) 取代 emoji 字符串匹配与 `[Cross]` 前缀协议
- **新库初始化**：`migrate` → `seed_platforms` → `seed_sources` → `createsuperuser`

## 常用命令

```bash
.venv\Scripts\python.exe manage.py fetch_hot [--source slug]          # 抓取热榜（upsert）
.venv\Scripts\python.exe manage.py fetch_news                          # 新闻采集漏斗（news 源 → NewsItem + 每日要闻）
.venv\Scripts\python.exe manage.py news_digest [--push]               # 重跑要闻精筛（不重采），--push 推飞书卡片
.venv\Scripts\python.exe manage.py feishu_chat [--model fast]         # 飞书 bot 对话中继（长驻；profile=FEISHU_CHAT_PROFILE）
.venv\Scripts\python.exe manage.py login_session <slug>               # Playwright 有头登录一次，存 sessions/<slug>.json
.venv\Scripts\python.exe manage.py analyze_hot [--platform slug] [--dry-run]  # AI 分析（趋势解读/关键词/情感/上升话题 + 落快照）
.venv\Scripts\python.exe manage.py embed_content [--limit N] [--reembed] [--dry-run]  # 语义向量回填/增量（需先装 pgvector 扩展）
.venv\Scripts\python.exe manage.py cleanup_hot [--days 7] [--dry-run]   # 清理旧热点（超保留窗口未刷新删除，HeatSnapshot 级联）
.venv\Scripts\python.exe manage.py seed_platforms                      # 初始化平台（幂等）
.venv\Scripts\python.exe manage.py seed_sources                        # 初始化默认源（幂等）
.venv\Scripts\python.exe manage.py test myapp.tests                    # 255 个测试全部通过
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
| [docs/api-reference.md](docs/api-reference.md) | API 端点、trends 结构、AI 工作台端点、前端超时 |
| [docs/fix-history.md](docs/fix-history.md) | 已知问题 & 修复记录 |

## 注意事项

- 环境：Django 6.0.6 + Python 3.13.7 + PostgreSQL 18
- 弱源已移除（2026-08-26）：知乎/头条（反爬/无公开 URL，anysearch 兜底质量差）、油管（youtube.com 被墙）、小红书/央视（无可用源）、兜底（旧关键词源垃圾）。当前热榜仅微博/百度/抖音/B站四平台
- Crawl4AI 复用招投标系统的 Docker 容器（宿主 11237，带 token）；`.env` 需配 `CRAWL4AI_URL=http://localhost:11237` + `CRAWL4AI_TOKEN`、`FIRECRAWL_API_KEY`、`ANYSEARCH_API_KEY`（见 .env.example）；anysearch CLI 默认 `~/.claude/skills/anysearch/scripts/anysearch_cli.py`
- 飞书 Markdown 转 post 格式，不支持表格
- AI 工作台会话持久化用 LangGraph checkpoint-postgres（`checkpoints` 等表自建，不入 migration）
- Windows 编码：用 `.venv\Scripts\python.exe -X utf8`；batch 文件必须 CRLF
