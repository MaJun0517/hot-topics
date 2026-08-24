# 数据采集机制

## 架构

采集基于「源 + 后端池」两层：`Source` 模型描述一个数据源（归属平台 / 类型 / 参数 / 后端链），`myapp/services/collectors/` 提供可复用后端，`myapp/services/ingest.py` 负责编排与入库。

```
collectors/
├── base.py            # CollectedItem 统一数据类 + BaseBackend 基类 + 限速/重试工具
├── public_api.py      # 通用公开 JSON API 后端（配置驱动，主后端）
├── crawl4ai.py        # 热榜页渲染后端（Crawl4AI，复用 11237 容器，0.9.x 适配）
├── firecrawl.py       # 热榜页云端兜底（Firecrawl，需 API key）
├── agent_reach.py     # 平台级扩平台（B站/油管）——暂缓：1.5.0 无 read 命令，需改直连底层工具
├── anysearch.py       # 关键词检索兜底（AnySearch）——默认源已停用（数据质量差）
└── hotlist_parsers.py # 热榜页解析器（百度真实结构 / 通用 ranked 解析）
```

- 后端池 `BACKEND_REGISTRY`（name → 后端类）在 `collectors/__init__.py`
- 路由：`run_source(source)` 按 `source.backend_chain` 依次尝试后端，首个非空结果胜出，全部失败返回 `([], error)`
- **新增源**：在 `seed_sources`（或数据库）里配置一条 `Source` 记录即可，后端池与编排层零改动
- 编排/入库在 `myapp/services/ingest.py`（`fetch_all` 并发跑所有启用源，max_workers=min(len(sources), 8)）

## 数据源

默认源由 `manage.py seed_sources` 初始化（幂等）。**验证后（2026-08-24）当前可用 3 源，其余暂缓停用**：

| 源 | Slug | 数据源 | 后端链 | 状态 |
|------|------|--------|--------|------|
| 微博热搜 | weibo-hot | `weibo.com/ajax/side/hotSearch`（公开 JSON API，需 Referer 头） | `public_api` | ✅ 可用 |
| B站热门 | bilibili-hot | `api.bilibili.com/x/web-interface/ranking/v2`（公开 JSON API） | `public_api` | ✅ 可用 |
| 百度热搜 | baidu-hot | `top.baidu.com/board?tab=realtime`（Crawl4AI 渲染） | `crawl4ai` → `firecrawl` | ✅ 可用（真实解析器） |
| 知乎热榜 | zhihu-hot | zhihu.com/hot | `crawl4ai` → `firecrawl` | ⏸ 暂缓：API 401 + headless 500（候选聚合站 rebang.today） |
| 头条热榜 | toutiao-hot | toutiao.com/trending（404，无公开 URL） | `crawl4ai` → `firecrawl` | ⏸ 暂缓停用 |
| 油管热门 | youtube-hot | agent-reach（1.5.0 无 read 命令） | `agent_reach` | ⏸ 暂缓：后端需改直连 yt-dlp；且 youtube.com 网络受限 |
| 关键词兜底 | keyword-fallback | AnySearch `query=今日热点` | `anysearch` | ⏸ 已停用：数据质量差（返回通用搜索页，非真实热点） |

> 旧平台（抖音/小红书/央视）在既有库中仍存在且 `is_active=True`（不再抓取）；如需可手动停用。已知限制与决策见 [fix-history.md](fix-history.md)「2026-08-24 P1 采集层验证发现」。

## 关键实现细节

- **源配置**：`Source` 模型字段 `source_type`（hotlist_page / agent_reach / keyword_search / rss）、`params`（JSON，如热榜页 URL）、`backend_chain`（后端优先级列表）、`is_active`、`sort_order`、`last_collected_at` / `last_result`。
- **后端链路由**：`run_source()` 按 `backend_chain` 依次尝试；某后端抛异常或返回空 → 降级下一后端；首个非空结果立即返回。错误隔离在源级别，单个源失败不影响其它源。
- **归一化**：四后端统一返回 `CollectedItem`（`title / url / heat_score / content / hot_level / published_at`）。
- **入库策略**：`ingest.save_items()` 按 `(platform, source_url)` upsert + 下榜删除，并写 `HeatSnapshot` 热度快照（幂等）。保留仍在榜文章的 id 与 AI 分析字段，只有真正下榜才清理；返回值 `(created, updated)` 均真实有效。`seen_urls` set 防止同批次重复 URL。
- **限速/重试**：`collectors/base.py` 提供 `RateLimiter`（最小间隔 + 抖动）与 `retry_with_backoff`（指数退避）。

## 各后端注意事项

**public_api**：通用公开 JSON API 后端，`source.params` 配 `url`/`headers`/`item_key`/`title_key`/`heat_key`/`url_key`/`url_template`（`{title}` 截断 40 字符再编码）。微博/B站主后端。
**Crawl4AI**：热榜页渲染后端，复用招投标系统的 Docker 容器（宿主 `11237`，`CRAWL4AI_URL=http://localhost:11237` + `CRAWL4AI_TOKEN`）；0.9.x 契约（`urls` 数组 + Bearer token + `markdown.raw_markdown`）。未配置时退化为直连 HTML。百度走 `parse_baidu_hotlist`（真实结构解析器：`[N ![img]]` 排名行 + 独立整数热度行 + `[标题](链接)`）。
**Firecrawl**：热榜页云端兜底（`/v1/scrape`，需 `FIRECRAWL_API_KEY`）。
**Agent-Reach**：暂缓 —— 1.5.0 CLI 无 `read` 命令（配置/诊断/skill 管理器），需改为直连底层工具（B站 `ranking/v2` 已被 public_api 覆盖、油管 yt-dlp、RSS feedparser）。
**AnySearch**：关键词检索兜底，`keyword-fallback` 源默认停用（数据质量差）。
