# 数据采集机制

## 架构

采集基于「源 + 后端池」两层：`Source` 模型描述一个数据源（归属平台 / 类型 / 参数 / 后端链），`myapp/services/collectors/` 提供可复用后端，`myapp/services/ingest.py` 负责编排与入库。

```
collectors/
├── base.py           # CollectedItem 统一数据类 + BaseBackend 基类 + 限速/重试工具
├── crawl4ai.py       # 热榜页抓取主后端（Crawl4AI）
├── firecrawl.py      # 热榜页兜底后端（Firecrawl）
├── agent_reach.py    # 平台级扩平台（B站/油管）
├── anysearch.py      # 关键词检索兜底（AnySearch）
└── hotlist_parsers.py # 热榜页通用解析工具
```

- 后端池 `BACKEND_REGISTRY`（name → 后端类）在 `collectors/__init__.py`
- 路由：`run_source(source)` 按 `source.backend_chain` 依次尝试后端，首个非空结果胜出，全部失败返回 `([], error)`
- **新增源**：在 `seed_sources`（或数据库）里配置一条 `Source` 记录即可，后端池与编排层零改动
- 编排/入库在 `myapp/services/ingest.py`（`fetch_all` 并发跑所有启用源，max_workers=min(len(sources), 8)）

## 数据源

默认源由 `manage.py seed_sources` 初始化（幂等）：

| 源 | Slug | 数据源 | 后端链 | 可靠性 |
|------|------|--------|--------|--------|
| 微博热搜 | weibo-hot | s.weibo.com/top/summary | Crawl4AI → Firecrawl | ⚠️ 页面结构依赖解析器 |
| 百度热搜 | baidu-hot | top.baidu.com/board?tab=realtime | Crawl4AI → Firecrawl | ⚠️ 页面结构依赖解析器 |
| 头条热榜 | toutiao-hot | toutiao.com/trending | Crawl4AI → Firecrawl | ⚠️ 页面结构依赖解析器 |
| 知乎热榜 | zhihu-hot | zhihu.com/hot | Crawl4AI → Firecrawl | ⚠️ 页面结构依赖解析器 |
| B站热门 | bilibili-hot | Agent-Reach 平台采集 | agent_reach | ✅ |
| 油管热门 | youtube-hot | Agent-Reach 平台采集 | agent_reach | ❌ 数据质量不稳定（历史 AnySearch 回退，返回工具链接非真实视频） |
| 关键词兜底 | keyword-fallback | AnySearch 关键词检索（query=今日热点） | anysearch | ⚠️ 仅作兜底 |

> 旧平台（抖音/小红书/央视）在既有库中可能仍存在，`seed_platforms` 不删除；如需停用可在验证阶段手动 `is_active=False`。

## 关键实现细节

- **源配置**：`Source` 模型字段 `source_type`（hotlist_page / agent_reach / keyword_search / rss）、`params`（JSON，如热榜页 URL）、`backend_chain`（后端优先级列表）、`is_active`、`sort_order`、`last_collected_at` / `last_result`。
- **后端链路由**：`run_source()` 按 `backend_chain` 依次尝试；某后端抛异常或返回空 → 降级下一后端；首个非空结果立即返回。错误隔离在源级别，单个源失败不影响其它源。
- **归一化**：四后端统一返回 `CollectedItem`（`title / url / heat_score / content / hot_level / published_at`）。
- **入库策略**：`ingest.save_items()` 按 `(platform, source_url)` upsert + 下榜删除，并写 `HeatSnapshot` 热度快照（幂等）。保留仍在榜文章的 id 与 AI 分析字段，只有真正下榜才清理；返回值 `(created, updated)` 均真实有效。`seen_urls` set 防止同批次重复 URL。
- **限速/重试**：`collectors/base.py` 提供 `RateLimiter`（最小间隔 + 抖动）与 `retry_with_backoff`（指数退避）。

## 各后端注意事项

**Crawl4AI**：热榜页主后端，抓取 HTML 后经 `hotlist_parsers` 解析。
**Firecrawl**：热榜页兜底后端，Crawl4AI 失败/空结果时启用。
**Agent-Reach**：平台级扩平台采集（B站/油管），返回平台热门内容。
**AnySearch**：关键词检索兜底（`keyword-fallback` 源，`query="今日热点"`）。
**油管**：数据质量不稳定（历史 AnySearch 回退，返回趋势工具链接非真实热门视频）。
