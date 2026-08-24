# 架构详解

## 概述

多平台热点内容聚合 + AI 分析 + 飞书推送系统。抓取多平台热点数据（Source 源驱动 + 后端池采集），用 jieba 做关键词提取和情感分析，通过飞书机器人推送每日速报。

## 技术栈

| 层级 | 技术 |
|------|------|
| 后端 | Django 6.0.6 · DRF · PostgreSQL 18（SQLite 已弃用） |
| 前端 | Vue 3 · Vite · Pinia · Vue Router · axios |
| 采集 | 后端池（Crawl4AI · Firecrawl · Agent-Reach · AnySearch）· ThreadPoolExecutor 并发 |
| AI | jieba TF-IDF · 词典情感 · DeepSeek LLM |
| 集成 | lark-cli（node.exe 直调）· 飞书 |

## 目录结构

```
hot-topics/
├── start.bat              # 一键启动脚本
├── .env                   # 全部配置（SECRET_KEY, DATABASE_URL, AI_LLM_*, FEISHU_USER_ID, CORS_ORIGINS）
├── db.sqlite3             # 【遗留】迁移前 SQLite 库，现用 PostgreSQL 18
├── myproject/
│   ├── settings.py        # django-environ 从 .env 读配置；DATABASES = env.db()
│   └── urls.py            # 根路由（/ → 5175, /admin/, /api/）
├── myapp/
│   ├── models.py          # Platform + HotArticle + Source + HeatSnapshot
│   ├── views.py           # API 端点（认证、刷新/AI 编排、趋势概览）
│   ├── serializers.py     # DRF 序列化器
│   ├── urls.py            # API 路由
│   ├── services/
│   │   ├── collectors/   # 采集后端池：agent_reach/anysearch/crawl4ai/firecrawl + hotlist_parsers
│   │   ├── ingest.py      # 编排层：fetch_all / analyze_all / run_refresh
│   │   ├── feishu.py      # 飞书推送
│   │   └── ai.py          # jieba + 情感 + LLM（配置读 settings）
│   └── management/commands/
│       ├── fetch_hot.py   # 薄包装 → ingest.fetch_all()
│       ├── analyze_hot.py # 薄包装 → ingest.analyze_all()
│       ├── seed_platforms.py # 幂等初始化平台
│       └── seed_sources.py # 幂等初始化默认源
└── frontend/              # Vue 3 + Vite（dev 端口 5175）
```

## 服务层职责

| 模块 | 职责 | 关键点 |
|------|------|--------|
| `collectors/` | 数据采集 | 后端池（agent_reach/anysearch/crawl4ai/firecrawl），按 `Source.backend_chain` 经 `run_source` 路由，统一返回 `CollectedItem`；加源零侵入 |
| `ingest.py` | 编排 | `fetch_all` / `analyze_all` / `run_refresh` 纯函数，API 视图进程内调用（无 subprocess 重入），为后台任务/定时采集预留边界 |
| `feishu.py` | 推送 | 速报渲染 + lark-cli 路径探测 + 发送；`FEISHU_USER_ID` 从 settings 读 |
| `ai.py` | 分析 | 关键词/情感/LLM；LLM 配置统一读 `settings.AI_LLM_*`（单一配置源） |

## 数据模型

### Platform（平台）
| 字段 | 类型 | 说明 |
|------|------|------|
| name | CharField(50) | 显示名，如"抖音" |
| slug | SlugField | URL 标识，如 `douyin` |
| color | CharField(7) | 主题色 #xxxxxx |
| icon | CharField(10) | emoji 图标 |
| display_type | ranked/feed | 展示类型 |
| sort_order | IntegerField | 排序 |
| is_active | BooleanField | 是否启用抓取 |

### HotArticle（热点文章）
| 字段 | 类型 | 说明 |
|------|------|------|
| title | CharField(200) | 标题 |
| source_url | URLField | 原文链接（与 platform 组合为 upsert 去重键） |
| platform | FK→Platform | 所属平台 |
| heat_score | IntegerField | 热度值 |
| hot_level | IntegerField | 热度等级（0普通/3热/5爆），结构化替代 emoji 文本判断 |
| summary | TextField | 摘要 |
| cover_image | URLField | 封面图 |
| ai_keywords | JSONField(list) | AI 关键词（每篇最多 8 个） |
| ai_sentiment | CharField(10) | positive/negative/neutral |
| ai_summary | TextField | LLM 趋势摘要 |
| ai_summary_type | CharField(20) | 摘要类型（platform/cross），替代 `[Cross]` 前缀协议 |
| ai_analyzed_at | DateTimeField | AI 分析时间 |

## 关键数据流

**一键刷新**（前端 🔄 → `POST /api/refresh/`）：
```
ingest.run_refresh()  # 进程内
 ├─ fetch_all()    → 所有启用源并发抓取（Source 驱动） → save_items(upsert + 下榜删除 + HeatSnapshot)
 ├─ analyze_all()  → jieba 关键词/情感 → 文章级落库
 │                  └─ with_llm=True → 平台摘要 + 跨平台洞察（ai_summary_type 区分）
 └─ feishu.push_report() → Markdown → node.exe 调 lark-cli → 飞书
```

**日常浏览**（GET）：`/api/platforms/`、`/api/articles/`（过滤/搜索/排序/分页）、`/api/trends/`（关键词云 + 情感分布 + LLM 摘要 + Top5）。
