# 已知问题 & 修复记录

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
| `test_ai_chart` 环境性失败 | `.env` 配了 `DEEPSEEK_API_KEY` 时图表 LLM 成功，不打兜底 WARNING，`assertLogs` 断言失败 | 非代码问题：测试环境去掉 key 即通过 |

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

## 2026-08-24 架构重构

| 问题 | 修复 |
|------|------|
| 刷新/AI 分析通过 subprocess 重入 Django，依赖 CWD、阻塞 worker | 抽 `services/ingest.py` 编排层，视图进程内调用 `run_refresh()` / `analyze_all()`，彻底删除 subprocess |
| 抓取器逻辑全堆在 `fetch_hot.py` 命令里，与存储耦合 | 抽 `services/scrapers/` 采集器包（base + 每平台一模块 + 注册表），命令瘦身为薄包装 |
| 飞书推送 130 行章鱼函数在 views.py | 抽 `services/feishu.py`（渲染/路径探测/发送），`FEISHU_USER_ID` 移入 `.env` |
| LLM 配置双源读取（settings vs ai.py os.environ），默认值漂移 | ai.py 统一读 `settings.AI_LLM_*`，删除模块级独立默认值 |
| 抖音爆/热靠 `'💥' in summary` 字符串匹配 | `HotArticle.hot_level` 结构化字段（0/3/5），抓取器直接落库，feishu 按字段判断 |
| `[Cross]`/`[平台]` 前缀协议隐式耦合 | `ai_summary_type` 字段（platform/cross）分类，trend_overview 优先按字段查询（兼容旧前缀） |
| 抓取全量 delete→create，id 全变、AI 分析被清 | `save_items` 按 `(platform, source_url)` upsert + 下榜删除，保留 id 与 AI 分析 |
| 前端默认平台硬编码 'douyin' | 从 `platforms[0]` 推导；refresh 超时 60s→300s 对齐后端；后端分页默认 5→10 |
| 热度"万"格式化/解析写两套 | 收敛到 `scrapers.base.parse_liked_count` / `extract_heat_num`；AnySearch 路径改为 `settings.ANYSEARCH_CLI` |
| trend_overview 跨平台洞察从未真正置顶 | 修正守卫逻辑：先移除已存在条目再插入最前（测试抓出） |
| 跨平台洞察被平台摘要覆盖 | 落点改选「非任一平台 Top1」的最低热度文章（新增测试） |

## 2026-08-24 P1 采集层验证发现

| 问题 | 根因 | 修复/状态 |
|------|------|-----------|
| Crawl4AI 后端按新版 API 写（`{url}` + `data.markdown`） | 实际复用的容器是 0.9.x（`{urls}` 数组 + Bearer token + `markdown.raw_markdown` 嵌套） | 适配 0.9.x：urls 数组 + `CRAWL4AI_TOKEN` + raw_markdown 解析（已提交 `3b4369e`） |
| 热榜页直连 HTML 拿不到列表 | 微博 302→登录页、知乎 403、百度列表 JS 渲染、头条热榜页 404（无公开 URL） | Crawl4AI 容器渲染：**百度可抓但需真实解析器**（结构是 `[N ![img]]`+热度独立行+`[标题](url)`）；**微博/知乎 headless 仍被反爬挡（容器 500）**；头条无解 |
| 聚合站可覆盖被挡平台 | — | rebang.today / tophub.today 经 Crawl4AI 渲染良好（`[标题](url)` 干净列表），为微博/知乎/百度/头条热榜的**候选替代方案**，待定 |
| agent-reach 1.5.0 无 `read` 命令 | CLI 是配置/诊断/skill 管理器；平台读取走 SKILL.md 路由到底层工具（B站搜索 API、yt-dlp、feedparser、Jina） | `AgentReachBackend` 假设的 `agent-reach read` 接口**不匹配** → 需改直连底层工具（B站 `ranking/v2`、yt-dlp、feedparser），已**暂缓** |
| AnySearch 关键词兜底数据质量差 | 返回通用搜索页（BBC/Facebook/聚合站首页等），heat=0，非真实热点 | 停用 `keyword-fallback` 默认源 |
| dev 库混入历次会话测试残留 | qctest/qctest2/qcerr 平台、`errsrc` 源（chain `['_boom']`）、旧抖音文章 | 已清理（源/平台/文章/快照级联删除） |
| 当前激活源全部停用/暂缓 | 热榜页无可行方案、agent-reach 后端待改写、兜底垃圾 | 微博/百度/知乎/头条/关键词兜底已停用；B站/油管仅剩激活但后端待改写 → 采集层暂不产数据，等待源方案确定 |

## 2026-08-24 数据源打通（public_api 后端）

| 问题 | 根因 | 修复/状态 |
|------|------|-----------|
| 四工具后端池对中文热榜页面力不从心 | 微博/知乎 headless 被反爬、头条无公开 URL、百度需真实解析器 | **新增配置驱动的 `public_api` 后端**：一个后端吃所有公开 JSON 热榜 API（`source.params` 配 url/item_key/title_key/heat_key/url_template） |
| 微博热搜取不到 | `weibo.com/ajax/side/hotSearch` 需 `Referer` 头否则 403 | source params 加 `headers: {Referer: weibo.com}` |
| 百度热搜拿不到 | Crawl4AI 渲染成功但通用 `N. 标题 热度` 解析器不匹配真实结构 | 写真实解析器：`[N ![]]` 排名行 + 独立整数热度行 + `[标题](链接)`（置顶项跳过，尾部 热/新 标签剥离） |
| 超长 URL 撑爆 `source_url`（varchar 200） | 微博搜索链接 quote 长标题后编码超长 | `source_url` 放宽到 500 + `public_api` 的 `{title}` 截断 40 字符 |
| 油管/YouTube 不可用 | 网络访问 youtube.com 超时（被墙） | 暂缓（需代理） |
| RSS 源不可达 | 36kr/cnbeta 等源在本网络取不到 | 暂缓（换可达源再做） |
| 知乎热榜 | API 401 + headless 500 | 暂缓（候选：聚合站 rebang.today 已验可渲染） |

**已打通（真实数据）**：微博热搜 51 条、B站热门 100 条、百度热搜 50 条 —— 经 `public_api`/`crawl4ai` 后端 + 入库 + 热度快照，`fetch_hot` 一键刷新稳定（upsert 幂等）。AnySearch/Firecrawl key 已配入 `.env`（云兜底可用，未入库）。

## 2026-06-29 修复

| 问题 | 根因 | 修复 |
|------|------|------|
| 飞书推送不全，仅显示标题行 | Windows 上通过 `lark-cli.cmd`（cmd.exe 包装器）传多行参数会截断换行符 | 用 `node.exe` 直接调用 lark-cli 入口脚本 `run.js`，bash 变量传递内容，多行完整送达 |
| 飞书推送失败（lark-cli 未安装） | Windows 上 Python subprocess 找不到 npm 全局安装的 lark-cli | `shutil.which('lark-cli')` 解析完整路径 + `%APPDATA%\npm` 回退 |
| 飞书推送不区分抖音热/爆 | 推送格式统一用 🔥，未读取 label | 按 hot_level 字段显示 `💥爆`，否则 `🔥` |
| 排行榜显示 10 条太多 | 默认全量展示，首屏过长 | 默认显示前 3 条，展开按钮切换 |
| 信息流只加载 5 条 | page_size=5 且无分页 | page_size→10，IntersectionObserver 无限滚动 |
| 关于/联系占据 header 空间 | 次要页面不应在主导航 | 移至 AppFooter，header 只保留首页 |
| 平台标签滚动时消失 | 无 sticky 定位 | `position: sticky; top: 56px` 固定在 header 下方 |
| 刷新按钮位置不直观 | 在 header 右侧，与内容区分离 | 移至 HomeView 标题栏，紧邻平台名和文章数 |

## 2026-06-28 修复

| 问题 | 根因 | 修复 |
|------|------|------|
| 微博 URL 是 `#hashtag#` 假链接 | `word_scheme` 返回话题标签非 URL | 校验 `http` 前缀，否则用搜索链接 |
| 抖音 `position` 缺失 | API 不返回 `position` 字段 | enumerate 索引兜底，`label` 映射热度 |
| 央视新闻只抓 4 条 | XPath `//h3//a` 过于严格 | 改为 `//a[@href]` 全量提取 + 过滤 |
| `enumerate(list)[:10]` 报错 | enumerate 对象不可切片 | → `enumerate(list[:10])` |
| 榜单残留旧数据不更新 | `update_or_create` 保留下榜文章 | 每次抓取先 `delete()` 再 `create`（后被 upsert 方案取代） |
| 同批次重复 URL | 央视首页多链指向同一 URL | `seen_urls` set 去重 |
| AI 趋势显示"暂无数据" | `trend_overview` 变量名 `articles` 漏改 | → `top_articles`，两处引用全部更新 |
| 跨平台洞察被平台摘要覆盖 | 先后存到同一 Top1 文章 | 跨平台洞察存到最低热度文章，平台摘要存到各自 Top1 |
| 关键词含 "hot/new/头条" 等干扰 | 停用词不够 + 平台关键词混入文章 | 停用词扩至 120+、平台关键词独立展示不混入 |
| 前端刷新超时 | 全局 axios timeout 仅 10s | 全局→30s，refresh→60s，analyze→120s |

## 通用注意事项

- Python 用 `.venv\Scripts\python.exe -X utf8` 避免 GBK 编码报错
- batch 文件必须 CRLF 换行（不是 LF）
- `start.bat` 不嵌套 cmd /k 引号
- 飞书 Markdown 会被转为 post 格式，不支持表格
- 油管数据质量不稳定（AnySearch 回退，返回工具链接非真实视频）
- `pip.exe` 启动器可能损坏，用 `python -m pip`；国内网络加清华镜像
- 变量重命名后必须检查整个函数的所有引用（Python 没有编译时检查）
