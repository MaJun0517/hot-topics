# 已知问题 & 修复记录

## 2026-08-29 首页 AI 分析面板改版（分点解读 + 精简 + 标签云保留）

| 改动 | 说明 | 状态 |
|------|------|-----------|
| 分点解读 | 趋势解读恢复分点布局（共同焦点/平台差异/值得关注/新闻 各一条，彩色标签 + 分隔点），字号 12.5→14px | 完成 |
| 文本精简 | `condense()` 按句切分、累计 ≤80 字截断补 `…`（尾部句读标点先剥掉）；**LLM 生成链路已删，纯前端展示端裁剪，不动已落库的分析数据** | 完成 |
| 区块取舍 | 情感分布环形图移除；**关键词标签云保留**（110px）；上升话题 Top5→Top3、去掉增长百分比列 | 完成 |
| 组件 | `AiTrendCard.vue` 重写；`DonutChart.vue` 保留于 charts/（暂无引用方） | 完成 |

## 2026-08-29 飞书 bot 对话中继（飞书私聊 → AI 工作台 → 回复）

| 改动 | 说明 | 状态 |
|------|------|-----------|
| 收消息 | lark-cli 子进程 `event consume im.message.receive_v1 --as bot --profile hot_topics`（NDJSON stdout + stderr `[event] ready` 标记；**stdin 必须保持打开**，无界运行 EOF=优雅退出；terminate() 而非 kill -9） | 完成 |
| **profile 隔离** | 本机 lark-cli 默认 profile 是另一项目（招投标系统 uvicorn:8001）的应用且其消费者在活跃收消息 → **不能动全局配置**；用 named profile（`config init --name hot_topics` + 全局 `--profile`）完全隔离，两 bus 共存 | 完成 |
| `services/feishu_chat.py` | `parse_event`（过滤 bot 回声/非文本/群聊）、有界 message_id 去重、open_id→`feishu_<open_id>` User→一人一 AiConversation、`run_agent_reply`（拼 assistant_delta；confirm_write 按 `FEISHU_CHAT_WRITE_POLICY` 默认 reject 自动处理续跑，上限 5 轮防死循环；空回复兜底查最后一条非空 assistant）、`handle_message` 单条异常隔离 | 完成 |
| `manage.py feishu_chat` | 长驻命令：后台线程等 ready 标记、逐行处理、SIGTERM 优雅退出；`_resolve_lark` **内联**（切直连 OpenAPI 后 feishu.py 已删该函数，命令不能 import） | 完成 |
| 发送 | `feishu.py` 加 `send_text(recipient, text)`——复用 `_send_markdown` 直连 OpenAPI，不落 PushRecord | 完成 |
| 采坑 | ①`connections.close_all()` 不能放 `run_agent_reply` 的 finally——TestCase 事务连接被关，测试报连接失效 → 抽 `close_db_connections()` 由命令层每轮调用 ②`done` 事件不带文本，最终回复=assistant_delta 拼接+DB 兜底 | 已修复 |
| 配置 | `FEISHU_CHAT_MODEL`(fast)/`FEISHU_CHAT_WRITE_POLICY`(reject)/`FEISHU_CHAT_PROFILE`(hot_topics) | 完成 |
| 测试 | `test_feishu_chat.py` 13 个（parse 过滤/去重/映射隔离/审批拒绝续跑/兜底/send_text）；全量 255 绿 | 完成 |

## 2026-08-29 飞书推送模板重构：热点=AI分析+Top10注明平台；新闻=AI分析+每来源前3条

| 改动 | 说明 | 状态 |
|------|------|-----------|
| 热点卡/Markdown | `build_report_card`/`build_report` 改为：AI 分析（跨平台洞察）+ **跨平台热度最高 10 条**（每条注明 `[平台]`，单列连续编号 1-10） | 完成 |
| 新闻卡/Markdown | `build_news_digest_card`/`build_news_digest_report` 改为：AI 分析（复用跨平台洞察）+ **每个新闻来源前 3 条**（`_group_news_by_source` 按 source_name 分组，ai_importance+heat 排序，**跨来源连续编号**） | 完成 |
| 排版 | 卡片统一**单列**（body.elements 全宽 markdown 块，去 column_set 双列） | 完成 |
| 辅助函数 | `_ai_insight_lines`（AI 分析取数，无快照回退 ai_summary）、`_news_line`、`_article_line(with_platform)` | 完成 |
| **实测** | 热点/新闻两张卡片真实推送成功（真实 message_id）；242 测试全绿（+模板断言：Top10 注明平台、新闻卡 AI 分析 + 来源分组） | 完成 |
| 渲染坑 | ①飞书卡片 markdown 把 `1. ` 当有序列表语法**吞掉编号**（首项 1/2/3 不显示，但 `4.` 保留）→ 编号改 `**N.**` 加粗 ②AI 分析 `[:300]` 截断「内容不全」→ limit 提到 2000 全文展示 ③新闻卡只查 `is_digest=True` 导致凤凰/财新（无 digest 标记）整源缺失 → 改查近 72h **全部**新闻（`NEWS_FRESHNESS_HOURS` 窗口），每来源前 3 ④**热点/新闻 AI 分析重复**（两卡共用整段洞察）→ 拆 `_hot_insight_lines`（trend_insight.hot）与 `_news_insight_lines`（trend_insight.news），各取所需 | 已修复 |

## 2026-08-29 飞书推送改直连 OpenAPI（去 lark-cli 依赖，修正应用归属）

| 改动 | 说明 | 状态 |
|------|------|-----------|
| **根因** | lark-cli 全局配置里是**另一个项目**的应用 `cli_aa186c417f38dbc2`（马俊在它语境下的 open_id 是 `ou_757b8e8...`）；hot-topics 该用 `cli_aabea151f938dbd7`（它语境下马俊 open_id 是 `ou_5f84...`，即原 `.env` 值）。lark-cli 全局单应用无法两项目共存 | 已定位 |
| **方案** | `feishu.py` 弃用 lark-cli，改**直连飞书 OpenAPI**：`_get_tenant_token`（app_id+secret 换 token，2h 缓存）+ `_post_message`（`im/v1/messages`，bot 身份，卡片 `interactive` / 文本 `post`）；`PushRecord`/`do_push`/API/前端全不变 | 完成 |
| 配置 | `.env`/settings 新增 `FEISHU_APP_ID`+`FEISHU_APP_SECRET`，`FEISHU_USER_ID` **还原**为 `ou_5f84...`（cli_aabea151f938dbd7 语境） | 完成 |
| open_id 反查 | union_id（租户内跨应用一致）→ 该应用 open_id：`GET /contact/v3/users/<union_id>?user_id_type=union_id` | 完成 |
| **实测** | 直连 OpenAPI 发卡片成功（真实 message_id）；242 测试全绿；前端无需改 | 完成 |

## 2026-08-29 飞书推送升级：Card 2.0 交互卡片 + 推送 API/历史 + AI 工具增强

| 改动 | 说明 | 状态 |
|------|------|-----------|
| 交互卡片 | `feishu.py` 新增 `build_report_card`/`build_news_digest_card`（Card 2.0，`schema:"2.0"` + header + column_set 分组），推送默认发卡片，`--msg-type interactive --content` 经 bash 传参链路发送；可回退 Markdown | 完成 |
| 推送 API + 历史 | 新增 `PushRecord` 模型（迁移 0013）+ `do_push` 统一入口（构建→发送→落库，失败也落库）+ `/api/feishu/push/`、`/api/feishu/history/`、`/api/feishu/preview/` 端点；接收人支持 user/chat + 显式指定（新增 `FEISHU_CHAT_ID` 配置） | 完成 |
| AI 工作台 `push_feishu` | 签名扩为 `(report_type, recipient, recipient_type)`，支持选速报/要闻 + 指定接收人/群，审批 confirm_write 保持，返回含 message_id | 完成 |
| 前端 | 采集页加「飞书推送」区块（速报/要闻按钮 + 历史表）；`ToolResultView` 加 push 专属绿色状态条 | 完成 |
| **实测** | 速报/要闻两张卡片真实推送成功（真实 message_id），历史落库；225+14=239 测试全绿；Vite build 通过 | 完成 |
| bot 身份切换 | 默认 `--as bot` 发送（消息显示为机器人而非马俊本人）。**坑**：bot 发送要求 `FEISHU_USER_ID` 是**本应用语境** open_id——`lark-cli auth status` 里的 `ou_5f84...` 是 lark-cli 登录态语境（报 `open_id cross app`），用 `lark-cli contact +get-user` 查得的 `ou_757b8e8...` 才行；已更新 .env | 完成 |
| 采坑记录 | ① Card 2.0 `column_set` 子节点是 `columns` 不是 `elements`（lark 200621 报错）② DRF GET `?format=` 会当内容协商后缀→404，preview 改用 `fmt` ③ bot 私聊 open_id 跨应用语境 ④ `column_set` 的 `weighted` 需配 `weight` | 已修复 |

| 改动 | 说明 | 状态 |
|------|------|-----------|
| 引入 pgvector | HotArticle/NewsItem 各加 `embedding VectorField(512)` + `embedding_model`（换 bge-m3 重嵌）+ HNSW 索引；迁移 0012 首操作 `CREATE EXTENSION IF NOT EXISTS vector`（扩展未装 fail-fast 属正确行为） | 完成（2026-08-29 实测：PG18 `vector 0.8.6` 已装，0012 已应用） |
| `services/embeddings.py` | 惰性单例 SentenceTransformer + 模块级锁串行；`model_available()` 未装降级；`embed_text/embed_batch/embed_missing`；`embed_content` 命令（`--limit/--batch-size/--reembed/--dry-run`） | 完成 |
| `services/semantic.py` + 工具 + 端点 | `semantic_search(query, top_n, source)` 用 `CosineDistance` 余弦升序；自带 `_last_collected_at()` 防与 tools.py 循环导入；`semantic_search` 工具（read 风险）+ `/api/search/semantic/`；System 提示词第 8 条 | 完成 |
| 增量嵌入钩子 | `fetch_all`/`run_news_funnel` 末尾 best-effort `embed_pending()`（封装 `embed_missing(cap=EMBED_BACKFILL_CAP)`，模型不可用/异常不抛出）——覆盖 run_refresh / fetch_hot / fetch_news 三个采集入口；`run_refresh` 聚合 fetch/news 子结果保持返回结构 | 完成 |
| 前端 | `api/index.js` semanticSearch；`ToolResultView` semantic 分支（相似度徽标）；首页「选题相似推荐」卡 | 完成（Vite build 通过） |
| 依赖 | `requirements.txt` +pgvector；`requirements-embeddings.txt`（sentence-transformers+torch 可选）；settings/.env.example 加 `EMBEDDING_*` 5 变量 | 完成 |
| 测试 | `test_semantic_search.py`（mock 嵌入层）；test_ai_tools 注册/风险；test_analysis 嵌入降级；测试库建库跑 0012 依赖扩展已装 | 完成（2026-08-29 实测：225 测试全绿，38.6s） |

## 2026-08-28 AI 工作台左侧会话栏取消收起功能

| 问题/改动 | 根因/说明 | 修复/状态 |
|------|------|-----------|
| 左侧对话管理（会话栏）有收起功能，可缩到 120px 只显示截断标题 | `WorkbenchView` 的 `panel-toggle` + `sidebarCollapsed` 状态 | **取消收起**：删除 `收起会话栏` 按钮、`sidebarCollapsed` 状态、`sidebar-collapsed` 布局类与 `.panel-toggle` 样式；会话栏恒 260px 全宽；header 仅剩标题 + 📊 用量 |

## 2026-08-28 AI 工作台输出改为 token 级流式（原：每步整段文本 + 前端打字机）

| 问题/改动 | 根因/说明 | 修复/状态 |
|------|------|-----------|
| 输出非真正流式：后端 `stream_mode='values'` 每步发**完整文本**，生成期间前端看不到任何增量，最终答案整段闪现 + 前端打字机补动画 | LLM 生成时无可视进度 | **token 级流式**：`streaming.py` 改 `stream_mode=['messages','values']`——messages 模式逐 token 发 `assistant_delta`（仅 `AIMessageChunk`，空 chunk 与 `ToolMessage` 结果过滤），values 模式保留中断/工具事件/取消/用量逻辑并新增 `step_end` 标记步边界；`_run_agent_turn`/`_resume_approval` 同步改 |
| 前端把每个 `assistant_delta` 当整段文本、每步新开气泡 | 旧协议语义 | `onDelta` 改**追加 token** 到当前流式气泡（无则新建）；新增 `onStepEnd`（补全当前气泡 + 计步 + 日志）；`api/ai.js` dispatchEvent 加 `step_end` 事件 |
| 打字机 reveal 与真流式重复 | 动画叠动画 | `ChatMessage` 移除 `TypewriterText` 改 markdown 直出（删除 `TypewriterText.vue`）；`MessageList` 移除 `tick` 绑定，滚动跟随由内容 watcher 承担 |
| 冒烟暴露：`messages` 模式把 `ToolMessage` 结果当流式文本发出（4515 字 JSON 显示为 assistant 气泡） | 只判 `content` 是 str，未限定消息类型 | 加 `isinstance(msg, AIMessageChunk)` 过滤；+测试断言 ToolMessage chunk 不产生 `assistant_delta` |
| 测试库销毁被残留连接阻塞（"test_hot_topics is being accessed by other users"） | `stream_chat_sync` 内部线程跑 asyncio，ORM 线程连接泄漏 | `test_ai_streaming` 加 `_consume` 助手：消费完强制 `connections.close_all()` + `gc.collect()` |
| 验证 | — | 浏览器冒烟：轮询 300ms 取样，内容长度单调递增 57→783→1675 字，确证逐 token 渲染；+1 单测（token 空过滤 + step_end + done） |

## 2026-08-28 工具调用层安全加固（SSRF / fail-open / 注入 / 超时 / 并行）

| 问题/改动 | 根因/说明 | 修复/状态 |
|------|------|-----------|
| `web_lookup`/`rss_read` 服务端抓任意 URL，AI 端点匿名可达 → SSRF | `rss_read` 用 feedparser 直连服务器抓取，guest 可探内网/云 metadata | **`_validate_url`**（`tools.py`）：仅 http/https、拒绝回环/内网/链路本地/`.internal`/`.local`/云 metadata 主机名，并 DNS 解析核对所有 IP（防 rebinding）；`web_lookup`/`rss_read` 接入，内网地址不发请求；+12 校验用例 |
| 风险表 `get_tool_risk` 默认 `read`（fail-open） | 新增写工具漏登记 `_TOOL_SPECS` 会静默自动执行 | **fail-closed**：默认改 `confirm_write`；`_execute_one_tool` 前置校验未知工具（先 `get_tool` 再判风险），避免对未知工具建审批/留 running 记录 |
| 外部网页/RSS/平台搜索结果原样喂 LLM，仅靠提示词防御 → prompt injection | `web_lookup`/`platform_search`/`rss_read` 返回不可信内容，指令可诱导模型 | 三个工具返回加 `_untrusted` 标记，`_tool_content` 对不可信结果内容前置「不可信数据·指令无效」前缀（剥离 `_` 私有键不进 artifact/LLM JSON）；System 第 5 条强化措辞 |
| 进行中工具无法取消，慢工具占死 SSE 流 | 取消只在 astream chunk 间检查，工具在 `to_thread` 里不可中断 | 读工具套 `asyncio.wait_for` 超时（`AI_TOOL_TIMEOUT_SECONDS` 默认 60s；写工具不设——放弃线程不会取消后台执行，超时对已批准操作更危险）；`tools_node` 执行前经 `is_cancelled` 门控，取消后未执行的工具跳过（同时保证每个 tool_call 都有对应 ToolMessage，不残留悬空调用） |
| 时效元数据 `Max(updated_at/published_at)` 随过滤子集变化 | 冷门关键词空结果 → `last_collected_at=None` → LLM 误判"数据过期" | **源级口径**：`_source_freshness()` 改取 `Source.last_collected_at`（热点按平台、资讯按 news 分类源），不再随查询子集变化 |
| 同轮多工具调用串行执行 | `tools_node` for 循环逐个跑，模型一次吐多个调用时延迟翻倍 | **读工具 `asyncio.gather` 并行**；写工具（含 interrupt 审批）保持串行；按原始调用顺序持久化/组装，防 assistant→tool 消息序列乱序 |
| `trigger_refresh` docstring 声称「飞书推送」 | 实际 `run_refresh()` 不推飞书，模型会向用户谎报 | docstring/注释改「采集→新闻漏斗→AI 分析（不推送飞书）」 |
| `_strip_dangling_tool_calls` 一刀切 | 一条消息混合有效+悬空 tool_call 时会整条摘掉 | **按调用粒度清理**：只摘无对应 ToolMessage 的单个调用，保留有效调用 |
| 注册层与实现层签名手工重复 → 漂移 | 实现层加参漏改注册层，schema 失真 | **签名一致性测试**：断言每个工具 `.func` 与 `tools.py`/`chart.py`/`report.py` 实现参数集一致 |
| token 估算只数正文，漏工具参数 | 压缩阈值决策忽略 tool_call args | `_estimate_tokens` 纳入工具调用参数 JSON 估算（仍为启发式，DeepSeek 无公开 tokenizer） |
| **冒烟暴露**：`_source_freshness` 返回 ISO 字符串后，调用点二次 `.isoformat()` 崩溃 | 把 `last_collected_at` 改源级口径时，`query_hot_topics`/`query_news`/`get_news_digest` 的 return 残留 `last_collected_at.isoformat()`（对 str 调 `.isoformat()` 抛 AttributeError）；测试库无 Source 行时 `_source_freshness` 返回 None、`.isoformat()` 短路，真实库有数据即崩——浏览器冒烟 3 次 `query_hot_topics` 全失败、agent 被迫兜底 | return 直接透传 `_source_freshness` 的字符串；**+2 回归测试**（真实建 Source 行断言 `last_collected_at` 返回 str）|

## 2026-08-28 工具调用层全面排查（sort 注入崩溃 / 超时崩溃 / 时效缺失）

| 问题/改动 | 根因/说明 | 修复/状态 |
|------|------|-----------|
| `sort` 参数无白名单 → LLM 传错字段名整轮报错 | `query_hot_topics`/`query_news` 直接把 `sort` 传给 `.order_by()`，非法字段抛 FieldError | **白名单拦截**：`_safe_sort()` 校验字段（热点 `heat_score/published_at/updated_at/first_seen_at/title/id/hot_level`，资讯 `ai_importance/published_at/heat_score/cluster_size/id`），非法则兜底默认排序（热度降序/重要度降序，保留方向）；+2 测试 |
| `page_size` 无上限 | 传 100000 直接执行，可能拖垮查询 | `_cap_page_size()` 封顶 **100** |
| `platform_search` v2ex 连接超时直接崩溃 | 只捕获 ValueError，未捕获 httpx 连接错误（ConnectTimeout） | bilibili/v2ex 统一 `except (httpx.HTTPError, ValueError)` 返回 error dict；超时 15→10s |
| 其它数据工具无 `last_collected_at` | 只给 query_hot_topics 加了时效字段 | `query_news`/`get_news_digest` 也返回 `last_collected_at`（Max(published_at)）；System 提示词第 7 条「时效」规则要求 agent 声明过期数据 |
| `generate_chart`/`export_report` 给 LLM 返回空 `{}` | `_chart`/`_report` 作为 artifact 被剥离，LLM 看不到任何结果，误以为失败 | 增加非下划线 `chart_summary`/`report_summary` 摘要，LLM 知道图表/报告已生成（`_chart` 仍走富内容事件） |
| bilibili 搜索 HTTP 412（无 wbi 签名）、web_lookup 连接 30s 才超时 | 外部接口限制 | bilibili 返回明确 error；web_lookup 超时 30→15s |

## 2026-08-28 AI 工作台 UI/操作优化 + 停止生成 + 悬空 tool_call 自愈

| 问题/改动 | 根因/说明 | 修复/状态 |
|------|------|-----------|
| 工具结果以原始 JSON 整段塞进卡片（`{"count":10,"items":[...]}`），参数全展开，观感最差 | `ToolResultCard` 直接 `JSON.stringify` 渲染 result | **按工具分发结构化渲染**：新增 `ToolResultView.vue`（`query_hot_topics`/`get_rising_topics` 表格、`get_news_digest`/`query_news` 列表、`get_collection_status` 状态行+绿红点、`get_trend_overview` 摘要、`web_lookup` 正文、其余折叠 JSON），热度万格式化/平台中文名/相对时间；兼容 live 对象与 DB 重放字符串 |
| 工具卡参数/结果全展开，长对话卡片堆积 | 参数与结果都默认展开 | 参数默认折叠（一行 `参数: key=val` 摘要 + 点开展开）；卡片头可折叠整卡；失败只留错误消息不铺 JSON；失败卡片红边框 |
| 无打字机效果，每步整段弹出 | 后端 `stream_mode='values'` 每 super-step 产完整文本，前端直接整段渲染 | **前端 reveal 打字机**：`TypewriterText.vue` 对收到的完整步骤文本做逐字/逐块 reveal（长文 ~800ms 内完成，尊重 `prefers-reduced-motion`）；assistant 节点渲染走 scoped slot + marked；每 tick 触发滚动跟随；不改后端流式协议（避免重写 SSE/中断/工具去重） |
| 无法停止生成，只能等整轮跑完 | 无取消机制 | **停止生成**：新增 `POST /api/ai/conversations/<id>/cancel/` 置 `_cancel_flags`（`streaming.py` 模块级 dict），SSE 循环每 chunk 检查后中断并发 `cancelled`（不发 done）；前端 `AbortController` 断开 SSE + `cancelConversation`，输入框流式时换「⏹ 停止」按钮 |
| 停止生成后下一条消息报 400 `insufficient tool messages` | 停止时若卡在「LLM 已发出 tool_calls 但工具消息未完成」，checkpoint 残留悬空 tool_call，下轮喂给 DeepSeek 触发 400 | **`agent_node` 自愈**：`_strip_dangling_tool_calls(messages)` 在调 LLM 前清洗——凡 assistant 消息的 tool_calls 未全部被 ToolMessage 应答（含部分应答的混合态），摘掉该条 tool_calls 并移除指向它的孤儿 ToolMessage；幂等，正常历史不受影响 |
| 重命名用浏览器 `prompt()`、删除用 `confirm()` 原生弹窗 | ConversationSidebar 用原生 API | **内联交互**：重命名改项内 `<input>`（autofocus+全选，Enter/blur 提交、Esc 取消）；删除改项内「确认删除？✓/✕」确认条，`confirming` 高亮，无原生弹窗 |
| 会话态模型下拉显示裸值 `fast`/`reason`，与着陆页全名不一致 | ChatInput option 文本裸写 | 下拉改显示 `DeepSeek-V4-Flash` / `DeepSeek-V4-Pro`（value 仍 fast/reason） |
| "Deep diving…"、统计行「轮」等英文/生硬文案 | 未中文化 | 深潜态改「正在分析热点」；统计行改「第 1 回合 · N 步」；复制回答带「已复制 ✓」内联反馈 |

## 2026-08-27 首页 UI 优化：单击交互 / 卡片 Top8 / AI 侧栏 / 统计语义 / toast+图标

| 问题/改动 | 根因/说明 | 修复/状态 |
|------|------|-----------|
| 首页行与弹窗手势不一致（首页双击、弹窗单击开原文/进详情） | HomeView 行 `@click.stop @dblclick.stop`，单击无反应却 `cursor:pointer`；悬浮「双击打开」提示仅桌面 hover 可见、触屏永不出现 | **统一单击**：首页热榜/新闻行改 `@click` 打开，删 dblclick + mousemove 悬浮提示逻辑与 `.dbl-tip` 样式；`nc-row` 补 `cursor:pointer` |
| 首页卡片渲染完整 Top100 与弹窗重复、DOM 重 | `platformCards` 每组 push 100 条全量渲染 + `max-height:220px` 内滚 | 卡片只渲染 **Top8**（`platformCards`/`displayNewsCards` slice），移除 `.pc-list/.nc-list` 内滚与滚动条样式；新闻首页拉取改 `page_size:8`；首页 DOM 从 449 行降到 64 行 |
| AI 分析被压 255px 侧栏，长文段落每行仅 ~15 字难读 | `home-layout` 固定 `side-col:255px` | **AI 保持在左栏但加宽到 304px**（保留「左侧 AI + 右侧聚合内容」布局）；`AiTrendCard` 纵向堆叠（趋势解读/关键词/情感/上升话题），`side-col: flex 0 0 300px`，≤900px 堆叠为单列 |
| 右侧底部留白（AI 左栏 1519px > 右栏内容 1422px，底部右侧 97px 空白带） | `.home-layout align-items:flex-start`，右栏高度由内容决定 | **两栏等高**：`align-items:stretch` + 右栏 flex column，两个 `.home-section` flex 伸展、grid `grid-auto-rows:1fr`、卡片 flex column、列表 `justify-content:space-between` 均匀分布填满（实测 gap 0，行距均匀）；`side-col align-self:flex-start` 防 AI 内容短时拉出空白卡 |
| 屏幕右缘一整条空白带（顶到底，滚动条右侧仍有空白） | 横向留白**双层叠加**：`.shell-content` 24px + `.home-layout` 20px + StatsStrip 20px margin = 右侧约 44px 空白；且内容区不贴右缘，与已贴边的 topbar 不一致 | **内容贴到滚动条**：`.shell-content` 改 `padding: 24px 0 24px 16px`（**右零边距**，左 16px 贴侧栏）、`.home-layout` 去掉 `padding:0 20px`、StatsStrip 去掉水平 margin；实测桌面内容右缘 = 滚动条左缘（gap 0，与 topbar 对齐）；移动端 media query 仍 16px 对称 |
| 统计卡语义误导（「今日热点」实为全库总数、「总热度」跨量纲求和） | count 取全表；各平台热度量纲不同（bilibili 单条可 1570 万 vs 微博 198 万） | 「今日热点」→**「在榜热点」**（保留总数）；「总热度」→**「峰值热度」**（复用 count 请求的 top-1 `heat_score`，原 `totalHeat` 移除） |
| 一键采集原生 alert + 整页 reload | MainLayout `handleCollect` 用 `alert()` + `window.location.reload()` | **换轻量 toast**（右上滑入、3.2s 自动消失、success/error 两态）+ `triggerRefresh()` 信号让首页后台重拉（免 reload）；新增 `utils/refreshBus.js` |
| 全站 emoji 图标与冷白线性设计不符 | 区块标题 🔥📰、平台 💬🔎🎵📺、AI 🤖、顶栏总览 🔥 均为 emoji | **换 lucide 线性图标**：新增 `utils/platformIcons.js`（slug→lucide：微博 MessageCircle/百度 Search/抖音 Music2/B站 Tv/RSS），应用于 PlatformTabs/PlatformModal/HomeView；区块标题 Flame/Newspaper；DashboardPanel `icon` 支持组件；AI 面板 Bot |
| 排名数字宽度抖动 | `.pc-rank/.nc-rank` 缺 `font-variant-numeric` | 补 `tabular-nums`（`pc-heat` 同步） |
| 移动端适配（用户声明不需要） | 桌面端产品，无需手机端 | **清理全部移动端代码**：MainLayout 汉堡按钮/抽屉侧栏/遮罩/768px 断点、Workbench 汉堡/wb-mask/800px 断点、HomeView 900px 断点、StatsStrip 700px 断点、NewsDetail 640px 断点均删除；侧栏恒显示、布局恒桌面；保留 Workbench 1100px 窄桌面紧凑适配与 `prefers-reduced-motion`（无障碍） |
| 默认滚动条太粗太黑 | 桌面端原生 15px 实色滚动条 | **细淡滚动条**：`::-webkit-scrollbar` 6px + 半透明浅灰 thumb（`--scrollbar-thumb`，明暗主题各自调淡），track 透明；注意标准属性 `scrollbar-color/width` 会激活标准渲染忽略 webkit 宽度，故用 `@supports (-moz-appearance:none)` 只喂 Firefox（thin+scrollbar-color） |
| 自定义滚动条反复调仍不好看 | 10px+渐变半截 thumb 观感一般 | **回退原生滚动条**：删除 `::-webkit-scrollbar` 系列与 `@supports` Firefox 规则、`--scrollbar-thumb*` 变量，恢复浏览器默认 15px 滚动条 |
| AI 分析与采集解耦，一键采集后分析仍过期 | `run_refresh` 只采集+新闻漏斗，AI 分析独立手动触发 | **采集链路自动跟跑 AI 分析**：`run_refresh()` 末尾调 `analysis.run_analysis()` + `save_snapshot()`（LLM 失败降级不阻塞采集，best-effort），`/api/refresh/` 透传 `analysis` 结果；新增 `test_refresh_triggers_analysis` / `test_refresh_analysis_failure_does_not_block` 回归 |
| 「数据已过期」横幅有歧义（易误以为是采集过期） | AI 面板顶部黄条提示分析快照超 60 分钟 | **删除横幅，改显示采集时间**：AiTrendCard 移除 `analysis.stale` 黄条与「新鲜」徽章，页脚改「数据采集于 X」（HomeView 传 `stats.lastCollected`），空态也附一行采集时间 |
| 顶栏平台栏（总览+各平台 tab）价值低 | 平台 tab 与首页卡片头弹窗重复，还占了整条顶栏 | **删除顶栏平台栏**：MainLayout 移除 `topbar-platforms`/`PlatformTabs`/`overview-tab` 及 `hotPlatforms`/`onPlatformSelect`/`platforms` 加载（含相关 CSS），删除 `PlatformTabs.vue` 死代码；顶栏仅显示页面标题 |
| 布局继续简化：不要顶栏，分类进侧栏，统计卡置顶 | 顶栏「总览」标题冗余；平台分类在顶部不如在侧栏顺路 | **顶栏整体移除 + 分类入侧栏 + 统计卡置顶**：删 `<header class="topbar">`/`page-title`/`TITLES`；侧栏新增「平台」分组（`side-label`，微博/百度/抖音/B站，lucide 品牌色图标，点击开 `PlatformModal`，复用 `hotPlatforms`/`openPlatform`/`getPlatforms`）；`side-nav` 加 `overflow-y:auto` 防导航项溢出；首页 5 统计卡成为主区首个元素 |
| 统计卡「接入平台」与「源正常」独立两张、缺采集时间 | 平台数与源健康本就关联，分两卡占用空间 | **合并 + 新增**：接入平台卡改「5 · 8」**水平排列**（平台数默认色 + 源正常绿色，`nums` 数组 + `.stat-nums` 横排，间距 12px），标签「接入平台 · 源正常」；新增「采集时间」卡（`stats.lastCollected`，即「8 小时前」），并**按时长着色**：≤1h 绿 / 1-3h 橙 / >3h 红（`stats.lastCollectedMinutes` + `collectedTone`） |
| 平台弹窗单实例不可拖动、一次只能开一个 | `platformModal` store 只有 `{isOpen, platform}`，MainLayout 挂单个 `PlatformModal` | **多开 + 可拖动**：store 改 `modals[]`（id/platform/z 层级，`open` 同平台置顶不重复、`close(id)`、`bringToFront`）；`PlatformModal` 改独立窗口实例（props `platform`/`modalId`，标题栏 `mousedown` 拖动、视口内夹紧、初始级联定位居中），MainLayout `v-for` 渲染多个；z 从 30 起（侧栏 20 之上、news 弹窗 100 之下） |
| 平台窗口初始位置偏低，底部被视口截断 | `initPos` 按固定 480px 高居中，实际窗口高达 82vh → top 227 + 764 = bottom 990 > 932 | **按 82vh 居中 + 夹紧**：`initPos` 用 `w=min(560,vw-16)`、`h=round(vh*0.82)` 计算基准，级联偏移后夹到 `[8, vw-w-8]` / `[8, vh-h-8]`，保证窗口完整在视口内 |
| 平台窗口靠下、不居中 | 按最大高度(82vh)定位使窗口偏上/偏大，用户希望正中 | **按实际高度精确垂直居中**：`centerVertically()` 在挂载与内容加载后量 `offsetHeight` 重算 y=（vh-h)/2；`userMoved` 标记拖动后不再动它；窗口 `max-height` 82vh→72vh（更适中）。实测窗口中心 467 = 视口中心 466 |

## 2026-08-27 AI 分析迭代：趋势解读拆热点+新闻 / 关键词修复 / 上升话题排序

| 问题/改动 | 根因/说明 | 修复/状态 |
|------|------|-----------|
| 趋势解读只有单一整段，未区分热点与新闻 | LLM 只喂 15 条全局 Top40 标题，没有按平台、也没有新闻维度 | **拆两段**：🔥热点（每平台各取 Top5，`per_platform` 各一句话 + `overview` 跨平台整合）+ 📰新闻（今日要闻直接整合）；LLM 输出 JSON `{hot:{per_platform,overview}, news}`，容错解析 + 规则兜底；`insight_text()` 压平成文本供 trends/feishu 等旧消费方 |
| 全局 Top40 按热度排序挤掉低热度平台（微博常缺席） | douyin/bilibili 热度远高于 weibo，低热度平台进不了 Top40 | 热点块改**每平台各取 Top5**（`_load_hot_by_platform`），四平台都进趋势解读 |
| 关键词碎片：英伟达→伟达、265/157 数字、人失联 | jieba 无品牌词切分 + TF-IDF 把数字当词 + 分词碎片 | `jieba.add_word` 实体词表（英伟达/特斯拉/泥石流/失联等 20 个）；`_valid_keyword` 过滤纯数字与停用词；关键词云与文章级关键词同步过滤 |
| 上升话题顺序看似随机 + 缺排名数字 | 新上榜项 score 全为 2.0，无次级排序；前端未显示排名 | `detect_rising_topics` 排序改 `(score, heat)` 双键降序（同档按热度）；前端上升话题列表加排名数字 1-N（前 3 高亮） |

## 2026-08-27 AI 分析模块重构：手动触发 + 新鲜度缓存

| 问题/改动 | 根因/说明 | 修复/状态 |
|------|------|-----------|
| 首页「AI 分析」区块长期空态 | AI 关键词/情感分析 2026-08-26 从采集链路移除后无数据源，`AiTrendCard` 恒显示「暂无分析数据」 | **重构为手动触发 + 新鲜度缓存**：新增 `TrendAnalysis` 快照模型（单行最新）+ `services/analysis.py`（四块内容：趋势解读/关键词云/情感分布/上升话题，复用 `ai_agent` 纯函数工具 + DeepSeek 单链路）+ `GET /api/ai-analysis/`（快照+新鲜度，GET 不触发计算）+ `POST /api/ai-analysis/run/`（手动重算，幂等覆盖）；首页卡片升级为多区块（趋势解读 + 词云 + 情感环形 + 上升话题 + 重新分析按钮 + 新鲜徽标），复用闲置的 `WordCloud/DonutChart/chartTheme` |
| `refresh_data` 一键采集 500 | 视图仍读 `result['feishu']/['analyze']`，而 `run_refresh()` 只返回 `{fetch, news}` → KeyError | 改为 `.get()` + 移除不存在的键，返回 `{success, message, detail, fetch, news}`；新增回归测试 |
| 两套 LLM 配置并存 | 旧 `ai.py` 走 `AI_LLM_*`（httpx 直连），工作台走 `DEEPSEEK_*`（langchain） | **统一 DeepSeek 单链路**：新增 `ai_agent/llm.py`（`invoke_sync`/`llm_available`），news 漏斗 AI 精筛与趋势解读共用；删 `ai.py` 的 LLM 函数、`ingest.analyze_all/_generate_llm_trends`、`/api/analyze/` 端点与 `AI_LLM_*` 配置；`ai.py` 保留纯规则（关键词/情感）；`analyze_hot` 命令重写为调 `analysis.run_analysis()` |
| 旧 `ai_summary` 停止写入后消费方断供 | 飞书速报「AI 趋势洞察」段 + 工作台 `get_trend_overview` 工具读文章级 `ai_summary` | **一并适配**：`trends.trend_overview` 优先读 `TrendAnalysis.payload`（趋势解读置顶 + 加权词云 + 情感），无快照回退文章级聚合；`feishu.build_report` AI 趋势段优先读快照 `trend_insight.text`；文章级 `ai_keywords/ai_sentiment` 仍在每次分析时回写（保住 `/api/articles/` chip、export_report） |
| 前端死代码 | `TrendSidebar`、`charts/` 部分组件、`analyzeArticles/getHeatHistory/getTrends` 无人引用 | 删除 `TrendSidebar.vue`、`charts/BarChart.vue`、`charts/LineChart.vue`、`api/index.js` 的 `analyzeArticles/getHeatHistory/getTrends`；保留 `WordCloud/DonutChart/BaseChart/chartTheme` 供新卡片复用 |

## 2026-08-26 新闻模块改热榜方式：来源卡片 + 弹窗

| 问题/改动 | 根因/说明 | 修复/状态 |
|------|------|-----------|
| 新闻页（`/news` 要闻 + 资讯流）与热榜展示割裂 | 用户要求新闻也走热榜交互 | **删 `/news` 列表页**（NewsView.vue 删除、导航项移除），首页改**按来源分卡片**（央视/凤凰/联合早报/财新，每源 Top5，`-published_at`）；点卡片开 **NewsModal**（`stores/newsModal.js`，仿 PlatformModal，Top50，点击条目 `router.push('/news/:id')` 进详情页）；**保留 `/news/:id` 详情页**（返回链接改「返回首页」） |
| 之前统一信息流的要闻/普通区分被否 | "他们不都是新闻吗" | 全部统一行样式，纯时间排序 |

## 2026-08-26 抖音置顶 banner 处理

| 问题/改动 | 根因/说明 | 修复/状态 |
|------|------|-----------|
| 抖音第 51 条是置顶 banner（无热度），被当普通热榜条目存成 heat=0 排最后 | `word_list` 里 `word_type=14` 的置顶项没有 `hot_value`；playwright intercept 路径 `parse_item_list` 以 heat=0 收进来 | **保留置顶项并排到队首**：新增 `HotArticle.is_pinned`（迁移 0010/0012），`parse_item_list` 按 `params.pinned_key/pinned_value` 检测（douyin: `word_type=14`），`save_items` 持久化；视图/模型排序 `['-is_pinned','-heat_score',...]`（置顶项队首，其余热度排序不变）；序列化暴露 `is_pinned`；前端 HomeView 卡片 / PlatformModal 显示「置顶」徽章（heat 0 显示「—」） |
| （先前误判）crawl4ai 渲染 50 条 vs playwright 51 条 | 不是 crawl4ai 漏渲染，是置顶 banner 无热度行被 `parse_douyin_hotlist` 自然跳过 | 两条路径语义一致：置顶项在 crawl4ai 路径天然被跳过，playwright 路径靠 `is_pinned` 标记保留并置顶 |

## 2026-08-26 采集兜底：firecrawl 欠费 → crawl4ai 顶替

| 问题/改动 | 根因/说明 | 修复/状态 |
|------|------|-----------|
| firecrawl 欠费 | 百度链 `crawl4ai→firecrawl→anysearch`、抖音链 `playwright→firecrawl` 的云兜底失效（firecrawl 只在主后端失败时才被调用，正常采集不受影响） | 从热榜链移除 firecrawl：百度 `['crawl4ai','anysearch']`；抖音 `['playwright','crawl4ai']`（自托管渲染兜底，不依赖云） |
| crawl4ai 渲染不到抖音 XHR 热榜 | 抖音是 SPA，`domcontentloaded` 时热榜未进 DOM（crawl4ai 容器更新后 `/crawl` 不变、`/llm` 走 DeepSeek） | `crawl4ai_render` 支持 `wait_for`（`'wait_for':'timeout:8000'`），后端从 `source.params.wait_for` 透传（语义同 firecrawl waitFor）；实测渲染出 50 条真实热榜 |
| crawl4ai 抖音 markdown 结构与 firecrawl 不同 | firecrawl：`[**标题**](url)` + `X.XK热度`；crawl4ai：`### [标题](url)![](...)` + `万热度` | `parse_douyin_hotlist` 统一匹配 `[标题](url)`（剥 `**`、忽略尾部图标、兼容 `### ` 前缀），两种结构都兼容；新增 crawl4ai 后端 wait_for 透传测试 |

## 2026-08-26 Playwright 配置加固

| 问题/改动 | 根因/说明 | 修复/状态 |
|------|------|-----------|
| `PLAYWRIGHT_SESSION_DIR=` 空值覆盖默认 | .env 里空字符串让 django-environ 认为 key 已设，覆盖 settings 默认 `BASE_DIR/'sessions'`，会话落到当前目录且 `sessions/` 目录不存在 | 删除 .env 空行恢复默认；.env.example 注释该行并加「勿留空覆盖默认」说明 |
| playwright chromium 缺失/版本漂移时静默降级 | 只查包不查二进制，`launch()` 抛异常被 run_source 静默吞掉降级到 crawl4ai，无日志 | `fetch()` 的 `launch()` 失败处打 warning + 重抛（run_source 照常降级 + 记录 last_result）；不预探测（避免额外 spawn 驱动 + `Task was destroyed` 退出噪音） |
| `playwright>=1.45` 未锁版本 | pip 升级可能要求新 chromium build，launch 失败直到重跑 `playwright install chromium` | requirements.txt 钉死 `playwright==1.62.0`（与已装 chromium-1234 对齐） |

## 2026-08-26 P4 资讯平台化改造（前端重构 + 后端清理）

| 问题/改动 | 根因/说明 | 修复/状态 |
|------|------|-----------|
| 品牌局限于「每日热点」，与新闻模块不符 | 只有热榜概念，不覆盖官方新闻 | **改名「热点资讯」**，顶栏「资讯总览」→「总览」，全站文案替换 |
| 首页加载/切换闪烁（先空态后填充、整页 opacity 0 卡住） | ①整页路由过渡在异步内容下 transitionend 不触发卡住 opacity 0；②空态→数据突然填充；③`v-reveal` 默认 opacity 0 被异步重渲染时序卡住 | **移除整页路由过渡 + reveal 改默认可见（仅视口外加 pending）+ 首页数据 60s 缓存（SPA 内切回首帧即内容）+ 骨架屏（尺寸对齐内容）+ 内容行淡入 feedIn** |
| 顶栏 tab 按钮顶部被裁/被白条遮挡（多次反馈） | ①`.topbar-tabs` `overflow-x:auto` 推导 `overflow-y:auto` 裁圆角；②`backdrop-filter:blur` 边缘白条伪影；③`PlatformTabs` 吸顶版 `z-index:99`+背景被 compact 继承，层级盖住相邻 pill | 加 tabs 纵向内边距、移除 blur、compact 重置 `z-index:auto`+背景透明、tabs 容器 `z-index:50` 最顶层、悬浮取消 `translateY(-1px)` |
| 顶栏 tab 重构（分段控件 → 按钮 + 平台色） | 扁平分段不满足「按钮 + 区分颜色」 | 定稿：**彩色按钮**——选中平台品牌色填充，未选中白底+品牌色描边/文字；`总览/要闻` accent 蓝；全部固定 `height:34px` 统一（emoji 字形高度差异致大小不一） |
| 首页信息流删除，各平台热榜升为主内容 | 信息流（跨平台最热）与平台热榜重复 | 删除信息流，**各平台热榜 2×2 大卡**（每平台 Top8，每平台单独拉取防霸榜）为主，今日要闻下移全宽；统计改 5 张分离卡片 + 悬浮特效 |
| 平台页 `/platform/:slug` 删除，改**平台热榜弹窗** | 平台内容独立页面价值低 | 移除路由 + PlatformView/FeedGrid/FeedCard；`PlatformModal`（Top100 + 爆/热徽章）由首页平台卡片 / 顶栏平台按钮触发，点击条目直达原文（Pinia 坑：state `open` 与 action `open` 同名冲突，改名 `isOpen`） |
| 热点详情页 `/article/:id` 删除 | 热榜无正文，详情页只有摘要/AI分析/轨迹，价值低 | 移除路由 + DetailView；点击热榜条目**直接打开原文链接**；清理 ArticleList/ArticleCard/getArticle/getRelated |
| 热榜文章不要封面图/正文概要 | 热榜标题+热度即可，抓 og:image/og:description 价值低且拖慢采集 | 移除 og:image 采集（fetch_og_image/CollectedItem.cover_image）+ FeedCard 简化为纯标题+标签/热度/关键词 |
| 新闻模块无详情页（有正文但看不到） | NewsItem.content 存正文，但列表只外链 | 新增 `/news/:id` 新闻详情页（官方源 HTML 正文 + 来源徽章/重要度/同题数/查看原文），列表行改站内跳转 |
| 历史数据（旧文章无封面/概要） | 采集只影响新数据 | 用户决定不回填；新增 `cleanup_hot` 命令按保留窗口（默认 7 天 `updated_at` 未刷新）清理旧热点，HeatSnapshot 级联 |
| 后端死端点清理 | 前端移除后 `related`、`heat-history` 无调用方 | 删除 `services/related.py`、`ArticleViewSet.related`、`heat_history` 视图/路由 及对应测试；移除 superpowers 设计/计划文档（已偏离实现） |

## 2026-08-26 采集链路精简：移除 AI 关键字/情感分析

| 问题/改动 | 根因/说明 | 修复/状态 |
|------|------|-----------|
| 热榜 AI 关键词覆盖仅 13%（只分析每平台 top10） | `analyze_all` 按 `PLATFORM_TOP_N=10` 分析 | **从采集链路移除 AI 关键字/情感分析**（`run_refresh` 不再调 `analyze_all`，只管采集）；已清空现有 `ai_keywords/ai_sentiment` 数据，待重新设计；手动 `analyze_hot`/`/api/analyze/` 仍可用 |
| 一键采集触发飞书推送 | `run_refresh` 末尾调 `push_report` | **飞书推送暂时关闭**（`run_refresh` 只采集），`push_report`/`push_news_digest` 仍可手动调用 |

## 2026-08-26 科技板块整体移除，新闻只保留官方权威

| 问题/改动 | 根因/说明 | 修复/状态 |
|------|------|-----------|
| 科技板块与抖音热榜覆盖重叠 | 抖音热榜已覆盖科技/趋势类热点，独立科技新闻冗余 | **删除全部科技源**（媒体 36氪/少数派/阮一峰/知乎RSS/IT之家/InfoQ + AI 企业 OpenAI/DeepSeek/Anthropic/DeepMind + GitHub 组织开源），新闻模块只保留官方权威 4 源（央视/凤凰/联合早报/财新）；前端/飞书移除科技要闻区块，`NewsItem` 科技行清理 |

## 2026-08-26 科技圈扩源：AI 企业官方资讯（移除 GitHub）

| 问题/改动 | 根因/说明 | 修复/状态 |
|------|------|-----------|
| GitHub release 版本号标题无意义（"v0.32.15"） | releases.atom 标题就是版本 tag，可读性差 | **移除 rss-github-ai**（源停用 + 残留清理），GitHub 项目动态不作要闻 |
| 科技圈缺 AI 企业一手资讯 | 只有媒体文章源 | **新增 Anthropic + Google DeepMind**（RSSHub `/anthropic/news`、直连 `deepmind.google/blog/rss.xml`），加原有 OpenAI/DeepSeek 共 4 家 AI 企业；Cohere 博客更新不频繁已移除；Kimi 无官方 RSS/RSSHub 路由未接入 |
| AI 企业源混入 API 文档噪音（DeepSeek 的 feed 全是 `api-docs.deepseek.com/guides/` 指南页，用户视为没用） | 官方 feed 把文档更新当"新闻" | **产品为主过滤**：AI 企业源（OpenAI/DeepSeek/Anthropic/DeepMind）标题含 api/beta/指南/文档/教程 等关键词 或 URL 属 `/guides/`/`/docs/`/`api-docs.` → 丢弃；LLM 打分提示词加"产品为主"原则（新产品/模型/开源/定价调整优先，文档/指南低分） |
| 组织开源动态缺失（GitHub org `.atom` 返回 0） | GitHub 不提供组织级活动 feed | **按组织建源**：deepseek-ai/openai/anthropics 三组织的关键仓库 `releases.atom` 合并（rss-github-*）；`agent_reach` 把裸版本号标题改写为 `<repo> <tag>: 首个变更`（如 `openai-python v3.3.1: deps: update dependencies`） |
| 科技要闻被官方挤空（候选 cap 40 被高借热官方占满，科技候选不足 6） | 候选按全局热度排序，官方霸榜 | **候选按分类各取 cap//2**（官方 20 + 科技 20），保证科技候选足够入选要闻 |
| 候选 cap 40 导致部分源内容被丢弃（DeepSeek/Cohere 采集到但没入库） | `ai_select` 只保存 top-40 候选簇 | **入库与精筛解耦**：所有簇代表篇全量入库（资讯流完整），仅 top-40 候选做 LLM 打分、每分类 top-6 入选要闻 |

## 2026-08-26 今日要闻重构：官方 + 科技双区块

| 问题/改动 | 根因/说明 | 修复/状态 |
|------|------|-----------|
| 今日要闻选错（科技评测当新闻） | 只有科技源（少数派/阮一峰等），无官方权威新闻；AI 精筛把技术文章评高分 | **新增 4 个官方源**（央视/凤凰/联合早报/财新，RSSHub 路由实测可用）；`Source.news_category` + `NewsItem.category`（official/tech）；要闻**按分类独立取前 6**（官方要闻 + 科技要闻两个区块），`/api/news/digest/` 返回 `{official, tech}` |
| 旧源残留污染资讯流（RSS 资讯 9 + RSS 2） | 已停用的旧合并源 + 迁移 backfill 遗留，source_name 旧 | 已删除，NewsItem 现只含官方/科技真实源数据 |
| 弱源/无源/垃圾平台冗余 | 头条/知乎 anysearch 兜底质量差、油管被墙、小红书/央视无源、兜底旧关键词源垃圾 | **已删除 6 个平台**（含级联源+文章），热榜仅剩微博/百度/抖音/B站；seed 同步，重跑不重建 |

| 平台排序冲突（小红书/知乎同 sort4、抖音/央视同 sort5）+ 首页热榜网格混入 news 平台 | 小红书/央视是历史遗留平台不在 seed；RSS/兜底已迁 NewsItem 表仍占热榜网格 | seed_platforms 补入小红书/央视并唯一化 sort_order（hot 1-9 / news 10-11）；HomeView `platformCards` 只取 `category==='hot'` 平台 |

## 2026-08-26 新闻模块：HOT/NEWS 分类 + 采集漏斗 + RSSHub/Playwright

| 问题/改动 | 根因/说明 | 修复/状态 |
|------|------|-----------|
| RSS/资讯无热度概念，塞进 HotArticle 只能 heat=0 垫底 | 资讯与热榜语义错位、数据被污染 | **平台按 `Platform.category`(hot/news) 分流**；资讯进独立 `NewsItem` 表（无热度语义，`heat_score`=借热度代理信号），热榜表不再混入 |
| 新闻信息量大、无法筛选 | 无产品形态 | **新闻采集漏斗**（`services/news.py`）：采集→硬过滤→去重→借热度(匹配热榜标题)→聚类(关键词 Jaccard)→AI精筛(cap 40,一次LLM)→每日要闻；`fetch_news`/`news_digest` 命令 + `/api/news/`、`/api/news/digest/`、`/api/news/sources/` API |
| 48h 新鲜度窗口把合法内容全滤掉（少数派 Matrix 滞后 2-5 天） | RSSHub `/sspai/matrix` 是精选内容，发布时间偏旧 | 新鲜度窗口与保留窗口对齐为 7 天（`NEWS_FRESHNESS_HOURS=168`），筛龄交给 AI 精筛 + 排序 + 保留裁剪 |
| 聚类阈值过紧，同题不合并 | jieba topk=5 关键词集被描述性词稀释，Jaccard 偏低 | 聚类专用关键词改 topk=3（聚焦实体词）+ Jaccard≥0.5 |
| AI 精筛 LLM 输出畸形/漏条 | 直接信任 LLM JSON | 一次调用让 LLM 给全部候选打分（1-10），`_parse_select_json` 容错（剥围栏/首尾大括号/逐条兜底），缺条用启发式（借热对数分位+簇数+新鲜度）补 |
| 首页「各平台热榜」全空 | **前端既有 bug**：`platformCards` 用 `a.platform`(FK id) 分组却按 `p.slug` 查表 | 改按 `a.platform_slug` 分组（`HomeView.vue`） |
| 抖音热榜爬不动（firecrawl 拿到整页「下载 APP」插屏；anysearch 兜底返回 chanmama 数据站垃圾，且 save_items 下榜删除把 50 条真实数据全清了） | 三因叠加：① **本地挂代理/梯子** → 抖音对境外 IP 弹插屏、热榜 XHR 根本不发起；② 抖音热榜接口字段改名 `hot_board_list`→`data.word_list`（配置过时）；③ playwright 后端用 `time.sleep` 轮询等待会阻塞事件循环，`on('response')` 处理器不触发 | ① 采集时勿挂代理（用户关梯子后 XHR 正常发起）；② `item_key` 改为 `data.word_list`（51 条真实热榜，热度 `hot_value`）；③ 改用 `page.wait_for_timeout` 泵事件循环；后端补真实 Chrome UA（默认 UA 带 HeadlessChrome 标识会被反爬识别）；**移除 anysearch 兜底**（垃圾比空更糟） |
| RSSHub `/36kr/news/latest` 503、`/zhihu/hotlist` 404 | 上游路由不稳/版本路由名不同 | 每源 chain 保留 `agent_reach` 直连原始 feed 兜底，rsshub 失败自动降级 |
| 知乎 Playwright 登录会话 | 需手动登录一次 + 小号风控 | `manage.py login_session zhihu-hot` 生成 `sessions/zhihu-hot.json`，无会话时静默降级 anysearch |

## 2026-08-25 采集链路优化：4 后端全部投入使用

| 问题/改动 | 根因/说明 | 修复/状态 |
|------|------|-----------|
| agent_reach 是死代码（`agent-reach read` CLI 不存在） | 1.5.0 CLI 无 `read` 命令；系统也无二进制 | **重写为直连底层工具**：RSS feedparser（`params.urls` 多 feed 逐个隔离）+ 油管 yt-dlp（`extract_flat` + `socket_timeout` 防挂死）；去掉 `AGENT_REACH_CLI` 依赖 |
| anysearch 只作独立关键词源且质量差已停用 | `fetch` 只读 `params.query`，非热榜源拿不到 query | 增强为**各平台末级兜底**：query 按平台派生（`_PLATFORM_FALLBACK`）、`host_hints` 优先保留目标平台域名、剔除聚合站/导航页垃圾；settings 补 `ANYSEARCH_API_KEY` 声明并显式传 subprocess env |
| 抖音无法采集（无公开 API，聚合站禁用） | `www.douyin.com/hot` 是 SPA，crawl4ai `domcontentloaded` 渲染不到 XHR 数据 | **firecrawl + `wait_for:8000` 渲染实测可取 50 条真实热榜**；新增 `parse_douyin_hotlist`（排名行→标题→`X.XK热度` 结构，热度 K→×1000，置顶 banner 跳过）；链 `['firecrawl','anysearch']` |
| 知乎/头条复活无果 | zhihu.com/hot 被反爬挡死（firecrawl 登录墙、crawl4ai 容器 500）；toutiao /trending 404 无公开 URL | 知乎/头条改**仅 anysearch 搜索兜底**（`['anysearch']`），实测返回导航页，质量有限——不作为真实热榜数据源，已记录 |
| `save_items` 同平台多源互删 | 下榜删除按 `(platform)` 维度 `exclude(source_url__in=seen_urls).delete()` | **一平台一源约束**：RSS 合并为单源 `rss-feeds`（36kr/少数派/阮一峰/知乎），不拆多源 |
| `douyin` 平台不在 `seed_platforms.py` | 抖音是旧库遗留平台，新库 seed 会跳过 douyin-hot | 补入 `seed_platforms`（ranked，sort_order 5） |
| `COLLECT_MAX_WORKERS` / `COLLECT_MIN_INTERVAL_SECONDS` 从未被读；`RateLimiter` 是死代码 | 硬编码 `min(len(sources),8)`；`run_source` 无限速 | 接线：`fetch_all` 读 `COLLECT_MAX_WORKERS`；`run_source` 每后端经 `get_rate_limiter().wait()`（`base.py` 注册表 + `reset_rate_limiters()`） |
| `Source` 无 admin 后台 | 手工加源只能改库 | 注册 `SourceAdmin`（list_editable is_active / filter / search） |
| `yt-dlp`、`requests` 不在 requirements.txt | 依赖 venv 传递安装，新环境必挂 | 补入 `requirements.txt`（yt-dlp==2026.08.19、requests==2.34.2） |

## 2026-08-25 前端重构：AI 工作台 + App Shell

| 问题/改动 | 根因/说明 | 修复/状态 |
|------|------|-----------|
| 审批卡/工具错误等硬编码颜色（`#fbbf24/#fffbeb/#ef4444`） | 未走令牌，深色模式无从谈起 | 全部改语义令牌（`--color-warn/error/success` 等），并新增 `[data-theme=dark]` 令牌覆盖块实现**全站深色模式**（main.js 读 localStorage） |
| 侧栏一直处于折叠样式 | `frame.dataset.sidebarCollapsed = undefined` 会把属性写成字符串 `"undefined"`（dataset 赋值 undefined 不删除属性） | 改用 `delete frame.dataset.*` 移除属性 |
| 顶栏「刷新/主题」与侧栏「一键采集/设置弹窗」功能重复 | 上轮新增一键采集 + 设置弹窗 | 顶栏移除刷新/主题/登录按钮，统一收进左下角设置弹窗（系统设置+账号管理）；采集走侧栏「一键采集」 |
| AI 工作台体验单薄 | 旧版是平铺消息列表 + 下拉用量 | 按 deepseek-harness 参考重构：三栏壳（会话侧栏/对话/详情）、落地开场视图、**节点式消息**（用户气泡/上下文注入/工具卡/图表/审批/深潜状态/统计行/回合尾部）、详情栏编排日志（turn/step/tool 实时） |
| `done` 事件缺用量 | 统计行需要真实 token/成本 | `streaming.py` 的 `_done_event` 携带 `usage/tool_rounds/cost`（复用 `cost.py: estimate_cost`） |
| 首页/采集页「上升话题」区块常空且冗余 | 依赖最近 6h 采集 + ≥50% 热度环比 | 已从首页与采集页移除（后端 `detect_rising_topics` 保留，未删） |
| 无聚合首页，`/` 即平台页 | 平台标签在顶栏、`/` 直接显示单平台内容 | 重做聚合首页：数据概览条 + 今日跨平台最热 + 各平台热榜 + AI 趋势解读；平台内容独立为 `/platform/:slug`（PlatformView），顶栏加「热点总览」标签 |
| 平台页标题重复 | 顶栏标题「平台热榜」+ 页内「平台 热榜」 | 顶栏标题显示当前平台名（如「百度 热榜」），页内标题删除 |
| `test_ai_chart` 环境性失败 | `.env` 配了 `DEEPSEEK_API_KEY` 时图表 LLM 成功，不打兜底 WARNING，`assertLogs` 断言失败 | 测试加 `override_settings(DEEPSEEK_API_KEY='')` 强制走兜底路径 → 环境无关，167 测试全绿 |

## 2026-08-25 P2/P3 工作台 & 前端重构

| 问题 | 根因 | 修复 |
|------|------|------|
| 真实服务器 SSE 报 `SynchronousOnlyOperation` | 异步流式路径直接调同步 ORM，测试夹具设了 `DJANGO_ALLOW_ASYNC_UNSAFE=true` 掩盖 | streaming.py 所有异步路径的同步 ORM 包 `_run_sync`（asyncio.to_thread） |
| `get_agent_graph()` 报 `settings.DATABASE_URL` 不存在 | settings 只有 `DATABASES = env.db()`，无该属性 | 新增 `_db_dsn()`：从 `DATABASE_URL` env 读，兜底从 settings.DATABASES 重建 |
| psycopg async 报 `ProactorEventLoop` 不兼容 | Windows `asyncio.run` 默认 Proactor | 流式协程改用 `SelectorEventLoop`（`_run_async`） |
| 审批挂起时发新消息 → DeepSeek 400（`insufficient tool messages`） | checkpoint 悬空 tool_call 被喂给 LLM | `_run_agent_turn` 开头检查 pending 审批，先处理再继续 |
| 多轮对话消息重复 + 孤立工具消息（Critical） | `_run_agent_turn` 每轮把 DB 全量历史当图输入，reducer 叠加 checkpoint | 只传新用户消息，历史由 checkpoint 提供；真实两轮集成测试钉住 |
| 审批恢复重放重复创建审批行 / 重跑前置读工具 | `interrupt()` 恢复从节点开头重放 | 审批按 `_tool_call_id` 幂等复用；工具执行按同键去重（`find_successful_run`） |
| 上下文压缩后 System 提示词排在 recent 之后 / 首轮无 System 提示词 | `add_messages` 按 id 原位替换；prepare_context 空判断失效 | 系统提示词改在 agent_node LLM 调用处本地前置；压缩用全新 id 重建（reducer 级测试钉住） |
| 每请求泄漏一条 Postgres 连接（跨事件循环） | 全局 checkpointer 连接绑定首个 loop | per-loop 图缓存 + `close_loop_graph` 请求结束关连接 |
| SSE `interrupts` 键读不到 → 审批流失效 | langgraph 1.2.11 values 模式用 `__interrupt__` | 改读 `__interrupt__` + `payload.value`，删死代码 `except GraphInterrupt` |
| 工具事件每个 state 快照重复推送 | values 模式每步全量快照 | `_collect_tool_events` 按 tool_call_id 去重 |
| `_sse` 序列化 datetime 报错 | 工具结果含 datetime 无 default | `_sse` json.dumps 加 `default`（datetime→isoformat） |
| 工作台/首页未登录点「AI 工作台」无反应 | 守卫静默重定向回首页 | 改匿名可用：后端 AI 端点去登录门槛，未登录落 guest 作用域 |
| 前端批准按钮误判为拒绝 | MessageList re-emit 把 approve 布尔换成 approvalId | 修正事件透传 `(approval, approve)` |
| collection-status 需登录 | 视图加了 IsAuthenticated | 去掉（公开页，规格未要求登录） |

## 通用注意事项

- Python 用 `.venv\Scripts\python.exe -X utf8` 避免 GBK 编码报错
- batch 文件必须 CRLF 换行（不是 LF）
- `start.bat` 不嵌套 cmd /k 引号
- 飞书 Markdown 会被转为 post 格式，不支持表格
- 油管数据质量不稳定（AnySearch 回退，返回工具链接非真实视频）
- `pip.exe` 启动器可能损坏，用 `python -m pip`；国内网络加清华镜像
- 变量重命名后必须检查整个函数的所有引用（Python 没有编译时检查）
