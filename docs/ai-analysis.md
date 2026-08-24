# AI 分析

实现位于 `myapp/services/ai.py`，配置统一读 `settings.AI_LLM_*`（单一配置源）。

## 1. 关键词提取（jieba TF-IDF）

- `jieba.analyse.extract_tags` 做 TF-IDF 提取
- **120+ 停用词**：中文虚词、时间词、平台名（抖音/微博…）、英文干扰词（hot/new/trending）、jieba 分词碎片
- 每篇文章提取 5-8 个关键词；平台级关键词单独展示，不混入文章关键词

## 2. 情感分析（词典匹配）

- **正面词**：业绩词（增长/夺冠/突破）、情感词（骄傲/治愈/逆袭）、事件词（发布/亮相/开通）
- **负面词**：体育词（出局/淘汰/惨败）、安全词（坠毁/枪击/遇难）、社会词（被查/断供/瘫痪）
- 计数比较 → positive/negative/neutral

## 3. LLM 趋势摘要（可选）

- 后端：DeepSeek API（OpenAI 兼容接口，`deepseek-chat` 模型）
- 配置：`.env` 中 `AI_LLM_ENABLED=True` + `AI_LLM_API_KEY` + `AI_LLM_API_URL` + `AI_LLM_MODEL`
- 生成内容：
  - **各平台趋势摘要** → 存到各平台 Top1 文章的 `ai_summary`，`ai_summary_type='platform'`
  - **跨平台洞察** → 存到「非任一平台 Top1」的最低热度文章（避免被平台摘要覆盖），`ai_summary_type='cross'`
- 前端展示：TrendSidebar 组件通过 `/api/trends/` 获取并显示

## 4. 分析流程

```
fetch_hot → upsert 入库 → analyze_hot → jieba 关键词+情感
                                          └→ --all → LLM 趋势摘要

点击刷新按钮 → /api/refresh/ → ingest.run_refresh()（进程内编排）→ 飞书推送
```

- `fetch_hot` 采用 upsert，不会清空仍在榜文章的 AI 分析字段；新入库文章需 `analyze_hot` 补充分析
- 文章级分析每平台取热度 Top10
