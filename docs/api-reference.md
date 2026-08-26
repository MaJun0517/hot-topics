# API 参考

## 端点

| 端点 | 方法 | 认证 | 说明 |
|------|------|------|------|
| /api/platforms/ | GET | 无 | 平台列表 |
| /api/articles/ | GET | 无 | 文章列表（搜索/过滤/排序/分页） |
| /api/articles/<id>/ | GET | 无 | 文章详情（含 ai_keywords/sentiment/summary） |
| /api/trends/ | GET | 无 | AI 趋势概览（关键词云+情感分布+LLM摘要+Top5文章） |
| /api/trends/?platform=weibo | GET | 无 | 单平台趋势概览 |
| /api/collection-status/ | GET | 无 | 采集状态（源健康 + 上升话题，返回 {sources, rising_topics}） |
| /api/refresh/ | POST | Token | 一键刷新（ingest.run_refresh()：抓取→AI分析(含LLM)→飞书推送，进程内） |
| /api/analyze/ | POST | Token | 触发 AI 分析（?llm=1 或 body.llm=true 时含 LLM 摘要） |
| /api/auth/register/ | POST | 无 | 注册 |
| /api/auth/login/ | POST | 无 | 登录 |
| /api/auth/logout/ | POST | Token | 退出 |
| /api/auth/me/ | GET | Token | 当前用户信息 |

### 新闻模块（资讯流 / 每日要闻）

| 端点 | 方法 | 认证 | 说明 |
|------|------|------|------|
| /api/news/ | GET | 无 | 资讯流分页（`?source=`来源名 icontains、`?digest=true`、`?category=official\|tech`、`?q=`、`?ordering=`） |
| /api/news/<id>/ | GET | 无 | 资讯详情（含 content/first_seen_at） |
| /api/news/digest/ | GET | 无 | 今日要闻，按分类分组返回 `{official: [...], tech: [...]}`（各取前 `?per_category=` 默认 6） |
| /api/news/sources/ | GET | 无 | 新闻源统计（source_name + category + cnt + latest） |

> 平台列表 `/api/platforms/` 新增 `category` 字段（`hot`/`news`），前端据此分流渲染（热榜 tab vs 要闻）。`/platform/rss` 等 news 分类平台页前端会重定向到 `/news`。

### AI 工作台（匿名可用，登录可选）

| 端点 | 方法 | 说明 |
|------|------|------|
| /api/ai/conversations/ | GET/POST | 会话列表 / 新建 |
| /api/ai/conversations/<id>/ | PUT/DELETE | 重命名 / 删除（+ checkpoint 清理） |
| /api/ai/conversations/<id>/messages/ | GET | 消息列表 |
| /api/ai/conversations/<id>/stream/ | POST | SSE 流式对话（body `{message, model}`；事件 `assistant_delta/tool/chart/report/approval_required/done/error`） |
| /api/ai/conversations/<id>/pending-approval/ | GET | 待确认审批 |
| /api/ai/approvals/<id>/resolve/ | POST | 批准/拒绝（body `{"approve": bool}`，SSE 续跑） |
| /api/ai/reports/download/<filename>/ | GET | 报告下载（xlsx 白名单防穿越） |
| /api/ai/usage/summary/?days=30 | GET | 用量汇总（totals + by_day） |

> SSE 事件说明：`tool` 事件内含 `tool_name/arguments/result/latency_ms/status`，可选 `chart`/`report` 富内容字段（不是独立事件）；`done` 事件携带本轮用量供前端统计行展示：`{message_id, model, usage: {input_tokens, output_tokens, total_tokens, cache_read_tokens}, tool_rounds, cost}`。

> 未登录（无 Token）请求落到 `guest` 用户作用域；`/api/articles/<id>/` 详情含 `heat_trajectory`（热度轨迹）。

分页默认 page_size=10（`page_size` 参数可调，上限 100）。文章列表支持 `?platform=`、`?q=`（标题/摘要搜索）、`?ordering=`（heat_score/published_at/created_at）。资讯列表支持 `?source=`（来源名）、`?digest=`、`?q=`、`?ordering=`（ai_importance/heat_score/published_at）。

## /api/trends/ 响应结构

```json
{
  "platform": null,
  "analyzed_count": 20,
  "top_keywords": ["关键词A", "关键词B"],
  "sentiment": {"positive": 3, "negative": 1, "neutral": 16},
  "trend_summaries": [
    "[Cross] 各平台热点差异明显...",   // 跨平台洞察置顶（按 ai_summary_type=cross 识别，兼容旧前缀）
    "[头条] 当前头条平台热点集中在...",
    "[微博] 当前微博热点呈现..."
  ],
  "articles": []
}
```

`trend_summaries` 来自所有有 `ai_summary` 的文章（非仅 Top20）。跨平台洞察用 `ai_summary_type='cross'` 字段识别并置顶。

## 前端超时配置

`frontend/src/api/index.js`：

| 接口 | 超时 | 原因 |
|------|------|------|
| 全局默认 | 30s | 普通 CRUD 请求 |
| `/api/refresh/` | 300s | 抓取并发 + LLM 摘要最多 ~7 次串行调用(每次≤30s)，前端超时需覆盖后端最坏情况 |
| `/api/analyze/` | 120s | jieba 分词 + 可选 LLM API 调用 |

后端 `/api/refresh/` 进程内同步执行，最坏 ~5 分钟（LLM 串行）；真正解耦需改为后台任务/定时采集（后续优化项）。
