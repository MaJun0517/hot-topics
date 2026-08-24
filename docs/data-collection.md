# 数据采集机制

## 架构

采集逻辑在 `myapp/services/scrapers/`：

```
scrapers/
├── base.py           # ScrapedItem 数据结构 + 共享 HTTP session(SESSION) + 解析工具
├── douyin.py         # 各平台模块：暴露 fetch() -> list[ScrapedItem]
├── weibo.py
├── toutiao.py
├── xiaohongshu.py
├── cctv.py
└── youtube.py
```

- 注册表 `SCRAPER_REGISTRY`（slug → fetch 函数）在 `scrapers/__init__.py`
- **新增平台**：写一个 `fetch()` 模块 + 注册到注册表，上层（ingest/命令/API）无需改动
- 入库/编排在 `myapp/services/ingest.py`

`ThreadPoolExecutor` 并发抓取 6 个平台，约 5-10 秒完成。

## 数据源

| 平台 | Slug | 数据源 | 方法 | 可靠性 |
|------|------|--------|------|--------|
| 抖音 | douyin | iesdouyin.com API | JSON | ⚠️ `label` 字段映射 `hot_level`（3=热, 5=爆） |
| 微博 | weibo | weibo.com API | JSON | ⚠️ `word_scheme` 常为 #hashtag# 格式 |
| 头条 | toutiao | toutiao.com API | JSON | ✅ ClusterId 做 URL 稳定 |
| 小红书 | xiaohongshu | xiaohongshu.com/explore | 页面 `__INITIAL_STATE__` | ⚠️ explore 页非实时热榜，likedCount 需解析"万" |
| 央视新闻 | cctv | news.cctv.com | HTML/lxml | ⚠️ 无热度值，XPath `//a[@href]` 全量提取 |
| 油管 | youtube | AnySearch CLI | 搜索回退 | ❌ 数据质量不稳定，仅列出趋势工具链接 |

## 关键实现细节

- **入库策略**：`ingest.save_items()` 按 `(platform, source_url)` upsert + 下榜删除。保留仍在榜文章的 id 与 AI 分析字段，只有真正下榜才清理；返回值 `(created, updated)` 均真实有效。`seen_urls` set 防止同批次重复 URL。
- **采集器接口**：每平台 `fetch() -> list[ScrapedItem]`。`ScrapedItem` 含 `title/url/heat_score/summary/hot_level`。
- **共享 HTTP 客户端**：`scrapers.base.SESSION`（httpx.Client 单例），连接池可被并发线程复用。
- **AnySearch 兜底**：CLI 路径从 `settings.ANYSEARCH_CLI` 读取（默认 `~/.claude/skills/anysearch/scripts/anysearch_cli.py`）。

## 各平台抓取器注意事项

**抖音**：API 返回 `{word, hot_value, label}`，无 `position` 和 `share_url`。用 enumerate 索引兜底 position；`label` 直接映射结构化 `hot_level`（0/3/5），不再写进 summary。
**微博**：`word_scheme` 可能是 `#话题#` 格式，必须校验 `scheme.startswith('http')` 后 fallback 到 `https://s.weibo.com/weibo?q={word}`。
**小红书**：explore 页面返回推荐/精选内容，非实时热榜。`likedCount` 可能是 `"1.5万"` 字符串（`parse_liked_count` 处理）。
**央视新闻**：宽松 XPath `//a[@href]` 抓取，过滤 `javascript:`/`mailto:` 等无效链接，title 长度需 ≥ 8。
**油管**：AnySearch 回退，仅返回趋势分析工具链接，非真实热门视频。
