# 数据采集机制

## 架构

采集基于「源 + 后端池」两层：`Source` 模型描述一个数据源（归属平台 / 类型 / 参数 / 后端链），`myapp/services/collectors/` 提供可复用后端，`myapp/services/ingest.py` 负责编排与入库。

```
collectors/
├── base.py            # CollectedItem 统一数据类 + BaseBackend 基类 + 每后端限速注册表
├── public_api.py      # 通用公开 JSON API 后端（配置驱动，主后端）
├── crawl4ai.py        # 热榜页渲染后端（Crawl4AI，复用 11237 容器，0.9.x 适配）
├── firecrawl.py       # 热榜页云端兜底（Firecrawl，需 API key；SPA 页支持 waitFor）
├── agent_reach.py     # 直连底层工具：RSS feedparser（parse_feed_urls 可复用）+ 油管 yt-dlp
├── anysearch.py       # 关键词检索末级兜底（AnySearch CLI，query 按平台派生 + host 过滤）
├── rsshub.py          # RSSHub 自托管 RSS 生成器（routes → 拼 RSSHUB_BASE_URL → feedparser）
├── playwright.py      # 浏览器自动化（intercept 截 XHR JSON / render 渲染 DOM / storage_state 会话）
└── hotlist_parsers.py # 热榜页解析器（百度真实结构 / 通用 ranked / 抖音结构）
```

- 后端池 `BACKEND_REGISTRY`（name → 后端类）在 `collectors/__init__.py`
- 路由：`run_source(source)` 按 `source.backend_chain` 依次尝试后端，首个非空结果胜出，全部失败返回 `([], error)`；**每后端调用前经 `get_rate_limiter().wait()` 限速**（`COLLECT_MIN_INTERVAL_SECONDS`）
- **新增源**：在 `seed_sources`（或数据库）里配置一条 `Source` 记录即可，后端池与编排层零改动
- 编排/入库在 `myapp/services/ingest.py`（`fetch_all` 并发跑所有启用源，`COLLECT_MAX_WORKERS` 控制并发）

## 数据源

默认源由 `manage.py seed_sources` 初始化（幂等）。平台按 `Platform.category`（hot/news）分流：

- **HOT 模块**（`save_items` 写 `HotArticle`）：**一平台一源约束** —— `save_items` 按 `platform` 下榜删除，同平台挂多源会互相删文章。
- **NEWS 模块**（`news.run_news_funnel` 写独立 `NewsItem`）：**无此约束** —— 跨源汇总去重 + 累积表按保留窗口裁剪，可一平台挂多源（按站点细分）。

当前配置：

| 模块 | 源 | Slug | 数据源 | 后端链 | 状态 |
|------|------|------|--------|--------|------|
| HOT | 微博热搜 | weibo-hot | `weibo.com/ajax/side/hotSearch`（公开 JSON API，需 Referer 头） | `public_api` → `anysearch` | ✅ 可用 |
| HOT | B站热门 | bilibili-hot | `api.bilibili.com/x/web-interface/ranking/v2`（公开 JSON API） | `public_api` → `anysearch` | ✅ 可用 |
| HOT | 百度热搜 | baidu-hot | `top.baidu.com/board?tab=realtime`（Crawl4AI 渲染） | `crawl4ai` → `firecrawl` → `anysearch` | ✅ 可用（真实解析器） |
| HOT | 抖音热榜 | douyin-hot | `www.douyin.com/hot`（SPA，XHR 驱动；接口字段为 `data.word_list`，2026-08-26 已适配） | `playwright`(intercept 截热榜 XHR) → `firecrawl` | ✅ 实测 51 条真实热榜；**采集时勿挂代理/梯子**（境外 IP 弹插屏、XHR 不发）；anysearch 已移除（返回数据站垃圾） |
| NEWS·官方 | 央视新闻 | rss-cctv | RSSHub `/cctv/news`（实测 200） | `rsshub` | ✅ 今日新闻 |
| NEWS·官方 | 凤凰网 | rss-ifeng | RSSHub `/ifeng/news`（实测 200） | `rsshub` | ✅ |
| NEWS·官方 | 联合早报 | rss-zaobao | RSSHub `/zaobao/realtime`（实测 200） | `rsshub` | ✅ |
| NEWS·官方 | 财新 | rss-caixin | RSSHub `/caixin/latest`（实测 200） | `rsshub` | ✅ |

> **科技板块已整体移除**（2026-08-26）：媒体（36氪/少数派/阮一峰/知乎RSS/IT之家/InfoQ）、AI 企业（OpenAI/DeepSeek/Anthropic/DeepMind）、GitHub 组织开源全部停用——与抖音热榜的科技/趋势覆盖重叠。新闻模块只保留官方权威新闻。
> 36氪/知乎RSS 原 feed 已死（36kr Cloudflare 反爬、zhihu 返回空），随科技板块一并移除。

> 已移除平台（2026-08-26）：知乎/头条（anysearch 兜底质量差）、油管（被墙）、小红书/央视（无源）、兜底（keyword-fallback 旧源垃圾）。当前热榜仅微博/百度/抖音/B站。

> 已知限制与决策见 [fix-history.md](fix-history.md)。RSSHub 自托管：`docker compose up -d rsshub redis`（`RSSHUB_BASE_URL` 配置，路由名以运行实例为准）。Playwright 需 `pip install playwright && playwright install chromium`；登录会话 `manage.py login_session <slug>`。

## 关键实现细节

- **源配置**：`Source` 模型字段 `source_type`（hotlist_page / agent_reach / keyword_search / rss）、`params`（JSON，如热榜页 URL）、`backend_chain`（后端优先级列表）、`is_active`、`sort_order`、`last_collected_at` / `last_result`。
- **后端链路由**：`run_source()` 按 `backend_chain` 依次尝试；某后端抛异常或返回空 → 降级下一后端；首个非空结果立即返回。错误隔离在源级别，单个源失败不影响其它源。
- **归一化**：五后端统一返回 `CollectedItem`（`title / url / heat_score / content / hot_level / published_at`）。
- **入库策略**：`ingest.save_items()` 按 `(platform, source_url)` upsert + 下榜删除，并写 `HeatSnapshot` 热度快照（幂等）。保留仍在榜文章的 id 与 AI 分析字段，只有真正下榜才清理；返回值 `(created, updated)` 均真实有效。`seen_urls` set 防止同批次重复 URL。**下榜删除按 platform 维度 → 一平台只挂一个源**。
- **限速/重试**：`run_source` 每后端经 `get_rate_limiter().wait()` 限速（`COLLECT_MIN_INTERVAL_SECONDS`）；`collectors/base.py` 另有 `retry_with_backoff`（指数退避，仅包网络异常用）。

## 各后端注意事项

**public_api**：通用公开 JSON API 后端，`source.params` 配 `url`/`headers`/`item_key`/`title_key`/`heat_key`/`url_key`/`url_template`（`{title}` 截断 40 字符再编码）。微博/B站主后端。
**Crawl4AI**：热榜页渲染后端，复用招投标系统的 Docker 容器（宿主 `11237`，`CRAWL4AI_URL=http://localhost:11237` + `CRAWL4AI_TOKEN`）；0.9.x 契约（`urls` 数组 + Bearer token + `markdown.raw_markdown`）。未配置时退化为直连 HTML。百度走 `parse_baidu_hotlist`（真实结构解析器）。**注意：SPA 页（如抖音）XHR 数据渲染不到，需 firecrawl + waitFor**。
**Firecrawl**：热榜页云端兜底（`/v1/scrape`，需 `FIRECRAWL_API_KEY`）。`source.params.wait_for` 可传毫秒数等 SPA 渲染（抖音 8000）。计费按次，别把已知必失败的 URL 放首位。
**Agent-Reach**：直连底层工具，无 CLI 依赖。`source_type=RSS` 走 `fetch_feed`（`params.urls` 多 feed 逐个隔离，feedparser）；`params.mode='youtube'` 走 `fetch_youtube`（yt-dlp `extract_flat` 只取元数据、`socket_timeout` 防挂死）。RSS `published_at` 转 aware UTC。`parse_feed_urls(urls, ...)` 已抽取为独立函数，供 **rsshub 后端复用**。
**RSSHub**：自托管 RSS 生成器（`docker compose up -d rsshub redis`，`RSSHUB_BASE_URL` 配置，可选 `RSSHUB_TOKEN` 拼 `?key=`）。`source.params.routes`（如 `['/36kr/news/latest']`）→ 拼 URL → `parse_feed_urls` 逐条解析。base 未配置 → 返回 `[]`（走链上下一个后端）。路由名以运行实例为准（`curl http://localhost:1200/` 列路由；`/zhihu/hotlist` 在部分版本为 404，由 agent_reach 直连兜底）。
**Playwright**：浏览器自动化后端（`pip install playwright && playwright install chromium`，未装则优雅返回 `[]`）。两种模式：`intercept`（截获 `intercept_url_pattern` 匹配的 XHR JSON，复用 public_api 的 item_key/title_key/heat_key/url_template 解析；页面自带签名天然绕过反爬，如抖音）；`render`（`wait_for_selector` 后 `inner_text('body')` → `get_hotlist_parser(slug)`）。`storage_state` 配置时加载 `sessions/<slug>.json`（缺失则静默走下一后端）；`login_wall_selector` 命中抛 `LoginWallError`（提示 `manage.py login_session`）。**抖音 XHR 字段需 DevTools 抓真实响应验证，字段不符自动落 firecrawl 兜底**。
**AnySearch**：各平台后端链的「末级兜底」。`query` 缺省按平台派生（`_PLATFORM_FALLBACK`，domain 取 CLI available_domains）；`host_hints` 优先保留命中目标平台域名条目（`_PLATFORM_HOST_HINTS`），剔除聚合站（`_BANNED_HOSTS`）与导航页垃圾（`_is_junk_item`：≤2 字标题 / 域名根路径 / 标题==query）。subprocess 显式传 `ANYSEARCH_API_KEY`（settings 需声明）。**质量有限：搜索结果是网页而非真实热榜**。
