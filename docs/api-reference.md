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
| /api/refresh/ | POST | 无 | 一键刷新（ingest.run_refresh()：抓取热榜 + 新闻漏斗 + **AI 分析自动跟跑** + 语义向量增量嵌入，进程内；返回 `{success, message, detail, fetch, news, analysis, embeddings}`） |
| /api/search/semantic/ | GET | 无 | 语义检索（`?q=&top_n=&source=all\|hot\|news`；需 pgvector 扩展 + sentence-transformers，返回 `{available, count, items:[{id,kind,title,url,platform,heat,summary,distance}], last_collected_at, error?}`） |
| /api/ai-analysis/ | GET | 无 | AI 分析快照 + 新鲜度（`{exists, is_fresh, stale, generated_at, fresh_window_minutes, data}`；GET 不触发计算） |
| /api/ai-analysis/run/ | POST | 无 | 手动触发 AI 分析（幂等覆盖最新快照；DeepSeek 未配置时趋势解读走规则兜底） |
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

### 飞书推送（Card 2.0 交互卡片 / Markdown）

| 端点 | 方法 | 认证 | 说明 |
|------|------|------|------|
| /api/feishu/push/ | POST | 无 | 推送飞书。body `{report_type: report\|digest, format: card\|markdown, recipient?, recipient_type?: user\|chat}`；默认卡片发 `FEISHU_USER_ID`，可显式指定接收人/群。返回 `{success, message, record:{id,status,report_type,channel,recipient,recipient_type,message_id}}`，每次推送落 `PushRecord` 历史 |
| /api/feishu/history/ | GET | 无 | 推送历史分页（`?page=&page_size=`），字段 report_type/channel/status/recipient/created_at/error_message/message_id |
| /api/feishu/preview/ | GET | 无 | 预览推送内容（不发送）：`?type=report\|digest&fmt=card\|markdown`。**参数用 `fmt` 而非 `format`**——DRF 会把 `format` 当内容协商后缀，GET 会 404 |

> 卡片为飞书 Card 2.0（`schema:"2.0"`），`column_set` 子节点必须是 `column`。接收人解析：显式 `recipient` 优先，否则 user→`FEISHU_USER_ID`、chat→`FEISHU_CHAT_ID`。发送走**直连 OpenAPI**（`FEISHU_APP_ID`+`FEISHU_APP_SECRET` 换 tenant_access_token，bot 身份），不依赖 lark-cli。

> 平台列表 `/api/platforms/` 含 `category` 字段（`hot`/`news`）：`hot` 分类进侧栏「平台」分组（点击开对应热榜窗口），`news` 分类来源在首页按来源卡片展示、点卡片弹窗看全量（详情走 `/news/:id`）。

### AI 工作台（匿名可用，登录可选）

| 端点 | 方法 | 说明 |
|------|------|------|
| /api/ai/conversations/ | GET/POST | 会话列表 / 新建 |
| /api/ai/conversations/<id>/ | PUT/DELETE | 重命名 / 删除（+ checkpoint 清理） |
| /api/ai/conversations/<id>/messages/ | GET | 消息列表 |
| /api/ai/conversations/<id>/stream/ | POST | SSE 流式对话（body `{message, model}`；事件 `assistant_delta/tool/chart/report/approval_required/done/cancelled/error`） |
| /api/ai/conversations/<id>/cancel/ | POST | 停止生成：置取消标记，SSE 循环当前步骤完成后中断（发 `cancelled`、不发 `done`） |
| /api/ai/conversations/<id>/context/ | GET | 当前会话上下文窗口占用（`{used_tokens, window: 1000000, used_pct}`，used 取最近用量真实 input+cache） |
| /api/ai/conversations/<id>/pending-approval/ | GET | 待确认审批 |
| /api/ai/approvals/<id>/resolve/ | POST | 批准/拒绝（body `{"approve": bool}`，SSE 续跑） |
| /api/ai/reports/download/<filename>/ | GET | 报告下载（xlsx 白名单防穿越） |
| /api/ai/usage/summary/?days=30 | GET | 用量汇总（totals + by_day + cost；cost 按用量记录时点逐条算，DeepSeek 高峰/空闲时段计费） |

> SSE 事件说明：`tool` 事件内含 `tool_name/arguments/result/latency_ms/status`，可选 `chart`/`report` 富内容字段（不是独立事件）；`done` 事件携带本轮用量供前端统计行展示：`{message_id, model, usage: {input_tokens, output_tokens, total_tokens, cache_read_tokens}, tool_rounds, cost}`；`cancelled` 在停止生成后发出。

> 未登录（无 Token）请求落到 `guest` 用户作用域；`/api/articles/<id>/` 详情含 `heat_trajectory`（热度轨迹）。

分页默认 page_size=10（`page_size` 参数可调，上限 100）。文章列表支持 `?platform=`、`?q=`（标题/摘要搜索）、`?ordering=`（heat_score/published_at/created_at）。资讯列表支持 `?source=`（来源名）、`?digest=`、`?q=`、`?ordering=`（ai_importance/heat_score/published_at）。

## /api/ai-analysis/ 响应结构

```json
{
  "exists": true,
  "is_fresh": true,          // now - generated_at <= AI_ANALYSIS_FRESH_MINUTES(默认60)
  "stale": false,
  "generated_at": "2026-08-27T09:30:00+08:00",
  "fresh_window_minutes": 60,
  "data": {
    "generated_at": "ISO8601",
    "analyzed_count": 40,
    "trend_insight": {
      "hot": {
        "points": [
          {"label": "共同焦点", "text": "跨平台整合要点（各自成段）"},
          {"label": "平台差异", "text": "…"},
          {"label": "值得关注", "text": "…"}
        ],
        "per_platform": {"微博": "该平台详细总结（2-3句）", "百度": "…", "抖音": "…", "B站": "…"}
      },
      "news": "今日新闻整合一段话（≤150字）",
      "llm": true                                  // llm=false 表示规则兜底
    },
    "keywords": [{"name": "泥石流", "value": 12.5}],             // 词云加权（过滤纯数字）
    "sentiment": {"positive": 8, "neutral": 29, "negative": 3},
    "rising_topics": [{"title": "…", "platform": "weibo", "heat": 123, "growth_ratio": 1.2, "first_seen_at": "…"}]
  }
}
```

无快照：`{"exists": false, "is_fresh": false, "stale": true, "generated_at": null, "fresh_window_minutes": 60, "data": null}`。

## /api/trends/ 响应结构

```json
{
  "platform": null,
  "analyzed_count": 20,
  "top_keywords": ["关键词A", "关键词B"],
  "sentiment": {"positive": 3, "negative": 1, "neutral": 16},
  "trend_summaries": ["今日热点集中在…"],   // 有快照时 = 最新 trend_insight 压平文本（insight_text）
  "articles": []
}
```

`/api/trends/`（AI 工作台 `get_trend_overview` 工具的后端）优先读最新 `TrendAnalysis` 快照（趋势解读置顶 + 加权词云 + 情感）；无快照时回退文章级 `ai_summary` 聚合（兼容历史数据）。

## 前端超时配置

`frontend/src/api/index.js`：

| 接口 | 超时 | 原因 |
|------|------|------|
| 全局默认 | 30s | 普通 CRUD 请求 |
| `/api/refresh/` | 300s | 抓取并发 + 新闻漏斗，前端超时需覆盖后端最坏情况 |
| `/api/ai-analysis/run/` | 120s | jieba 分词 + 一次 DeepSeek 趋势解读调用 |

后端 `/api/refresh/` 进程内同步执行（含 AI 分析），最坏约 2-4 分钟；真正解耦需改为后台任务/定时采集（后续优化项）。
