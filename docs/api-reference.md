# API 参考

## 端点

| 端点 | 方法 | 认证 | 说明 |
|------|------|------|------|
| /api/platforms/ | GET | 无 | 平台列表 |
| /api/articles/ | GET | 无 | 文章列表（搜索/过滤/排序/分页） |
| /api/articles/<id>/ | GET | 无 | 文章详情（含 ai_keywords/sentiment/summary） |
| /api/trends/ | GET | 无 | AI 趋势概览（关键词云+情感分布+LLM摘要+Top5文章） |
| /api/trends/?platform=douyin | GET | 无 | 单平台趋势概览 |
| /api/collection-status/ | GET | Token | 采集状态（源健康 + 上升话题，返回 {sources, rising_topics}） |
| /api/refresh/ | POST | Token | 一键刷新（ingest.run_refresh()：抓取→AI分析(含LLM)→飞书推送，进程内） |
| /api/analyze/ | POST | Token | 触发 AI 分析（?llm=1 或 body.llm=true 时含 LLM 摘要） |
| /api/auth/register/ | POST | 无 | 注册 |
| /api/auth/login/ | POST | 无 | 登录 |
| /api/auth/logout/ | POST | Token | 退出 |
| /api/auth/me/ | GET | Token | 当前用户信息 |

分页默认 page_size=10（`page_size` 参数可调，上限 100）。文章列表支持 `?platform=`、`?q=`（标题/摘要搜索）、`?ordering=`（heat_score/published_at/created_at）。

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
    "[抖音] 当前抖音热点呈现..."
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
