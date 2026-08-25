# 数据采集机制

## 架构

采集基于「源 + 后端池」两层：`Source` 模型描述一个数据源（归属平台 / 类型 / 参数 / 后端链），`myapp/services/collectors/` 提供可复用后端，`myapp/services/ingest.py` 负责编排与入库。

```
collectors/
├── base.py            # CollectedItem 统一数据类 + BaseBackend 基类 + 每后端限速注册表
├── public_api.py      # 通用公开 JSON API 后端（配置驱动，主后端）
├── crawl4ai.py        # 热榜页渲染后端（Crawl4AI，复用 11237 容器，0.9.x 适配）
├── firecrawl.py       # 热榜页云端兜底（Firecrawl，需 API key；SPA 页支持 waitFor）
├── agent_reach.py     # 直连底层工具：RSS feedparser + 油管 yt-dlp（去 CLI 依赖）
├── anysearch.py       # 关键词检索末级兜底（AnySearch CLI，query 按平台派生 + host 过滤）
└── hotlist_parsers.py # 热榜页解析器（百度真实结构 / 通用 ranked / 抖音结构）
```

- 后端池 `BACKEND_REGISTRY`（name → 后端类）在 `collectors/__init__.py`
- 路由：`run_source(source)` 按 `source.backend_chain` 依次尝试后端，首个非空结果胜出，全部失败返回 `([], error)`；**每后端调用前经 `get_rate_limiter().wait()` 限速**（`COLLECT_MIN_INTERVAL_SECONDS`）
- **新增源**：在 `seed_sources`（或数据库）里配置一条 `Source` 记录即可，后端池与编排层零改动
- 编排/入库在 `myapp/services/ingest.py`（`fetch_all` 并发跑所有启用源，`COLLECT_MAX_WORKERS` 控制并发）

## 数据源

默认源由 `manage.py seed_sources` 初始化（幂等）。**一平台一源约束**：`save_items` 按 `platform` 下榜删除，同平台挂多源会互相删文章，故 RSS 合并为单源 `rss-feeds`。当前配置：

| 源 | Slug | 数据源 | 后端链 | 状态 |
|------|------|--------|--------|------|
| 微博热搜 | weibo-hot | `weibo.com/ajax/side/hotSearch`（公开 JSON API，需 Referer 头） | `public_api` → `anysearch` | ✅ 可用 |
| B站热门 | bilibili-hot | `api.bilibili.com/x/web-interface/ranking/v2`（公开 JSON API） | `public_api` → `anysearch` | ✅ 可用 |
| 百度热搜 | baidu-hot | `top.baidu.com/board?tab=realtime`（Crawl4AI 渲染） | `crawl4ai` → `firecrawl` → `anysearch` | ✅ 可用（真实解析器） |
| 抖音热榜 | douyin-hot | `www.douyin.com/hot`（SPA，需 waitFor=8000 渲染） | `firecrawl` → `anysearch` | ✅ 可用（实测 50 条；crawl4ai 渲染不到 XHR） |
| RSS 资讯 | rss-feeds | 36kr/少数派/阮一峰/知乎 RSS（实测可达） | `agent_reach`（feedparser） | ✅ 可用 |
| 油管热门 | youtube-hot | yt-dlp 直连（extract_flat 只取元数据） | `agent_reach` | ⏸ best-effort：youtube.com 网络受限，多超时返回空 |
| 知乎热榜 | zhihu-hot | zhihu.com/hot | `anysearch` | ⏸ 仅搜索兜底：firecrawl 登录墙 + crawl4ai 500，非真实热榜 |
| 头条热榜 | toutiao-hot | 无公开 URL（/trending 404） | `anysearch` | ⏸ 仅搜索兜底：返回导航页，质量有限 |
| 关键词兜底 | keyword-fallback | AnySearch `query=今日热点` | `anysearch` | ⏸ 停用：数据质量差 |

> 已知限制与决策见 [fix-history.md](fix-history.md)。抖音平台已补入 `seed_platforms`（原旧库遗留）。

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
**Agent-Reach**：直连底层工具，无 CLI 依赖。`source_type=RSS` 走 `fetch_feed`（`params.urls` 多 feed 逐个隔离，feedparser）；`params.mode='youtube'` 走 `fetch_youtube`（yt-dlp `extract_flat` 只取元数据、`socket_timeout` 防挂死）。RSS `published_at` 转 aware UTC。
**AnySearch**：各平台后端链的「末级兜底」。`query` 缺省按平台派生（`_PLATFORM_FALLBACK`，domain 取 CLI available_domains）；`host_hints` 优先保留命中目标平台域名条目（`_PLATFORM_HOST_HINTS`），剔除聚合站（`_BANNED_HOSTS`）与导航页垃圾（`_is_junk_item`：≤2 字标题 / 域名根路径 / 标题==query）。subprocess 显式传 `ANYSEARCH_API_KEY`（settings 需声明）。**质量有限：搜索结果是网页而非真实热榜**。
