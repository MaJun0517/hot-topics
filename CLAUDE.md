# 每日热点平台 — 项目文档

## 概述

多平台热点内容聚合 + AI 分析 + 飞书推送系统。
抓取 6 个中文互联网平台的热点数据，用 jieba 做关键词提取和情感分析，通过飞书机器人推送每日速报。

## 启动

```bash
# 双击 start.bat 或
start.bat
```

自动启动 Django (0.0.0.0:8000) 和 Vue (0.0.0.0:5173)。首次运行会自动安装依赖、执行 migrate。

启动后访问：
- 前端：http://localhost:5173
- API：http://localhost:8000/api/
- 管理后台：http://localhost:8000/admin/

## 架构

```
项目2/
├── start.bat              # 一键启动脚本
├── db.sqlite3             # SQLite 数据库（248KB）
├── .env                   # 环境变量（SECRET_KEY, DEBUG, AI_LLM_*）
├── requirements.txt       # Python 依赖
├── manage.py              # Django 入口
├── myproject/             # Django 项目配置
│   ├── settings.py        # 数据库、CORS、DRF、日志、AI 配置
│   └── urls.py            # 根路由（/ → 5173, /admin/, /api/）
├── myapp/                 # Django 应用
│   ├── models.py          # Platform + HotArticle 模型
│   ├── views.py           # API 端点（认证、刷新+飞书推送、趋势概览+LLM摘要）
│   ├── serializers.py     # DRF 序列化器
│   ├── urls.py            # API 路由
│   ├── services/
│   │   └── ai.py          # jieba 关键词 + 词典情感 + LLM 摘要（120+停用词）
│   └── management/commands/
│       ├── fetch_hot.py   # 6 平台并发抓取（先清旧数据再导入新数据）
│       └── analyze_hot.py # AI 分析编排（每平台 Top10，--all 含 LLM 摘要）
└── frontend/              # Vue 3 + Vite 前端
    ├── vite.config.js     # /api → :8000 代理
    └── src/
        ├── App.vue        # 根组件（Header + Router + Footer）
        ├── api/index.js   # Axios 封装（8 个 API 函数 + Token 拦截器 + 差异化超时）
        ├── views/
        │   ├── HomeView.vue    # 首页（平台标签 + 文章列表/网格 + AI 趋势侧栏）
        │   └── DetailView.vue  # 文章详情（含 AI 分析面板）
        └── components/    # 9 个组件
            ├── AppHeader.vue, AppFooter.vue
            ├── PlatformTabs.vue, ArticleList.vue, ArticleCard.vue
            ├── FeedGrid.vue, FeedCard.vue
            ├── TrendSidebar.vue    # AI 趋势解读（关键词云+情感分布+LLM摘要）
            └── LoginModal.vue, RegisterModal.vue
```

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
| source_url | URLField | 原文链接（去重键） |
| platform | FK→Platform | 所属平台 |
| heat_score | IntegerField | 热度值 |
| summary | TextField | 摘要 |
| cover_image | URLField | 封面图 |
| ai_keywords | JSONField(list) | AI 提取的关键词（每篇最多 8 个） |
| ai_sentiment | CharField(10) | positive/negative/neutral |
| ai_summary | TextField | LLM 生成的趋势摘要（含跨平台洞察） |
| ai_analyzed_at | DateTimeField | AI 分析时间 |
| published_at | DateTimeField | 发布时间 |
| created_at | DateTimeField | 入库时间 |

## 常用命令

```bash
# 项目目录
cd "C:\Users\Ma191\Desktop\项目2"

# 抓取最新热点（先清空旧数据，再导入新数据）
.venv\Scripts\python.exe manage.py fetch_hot

# AI 分析（关键词+情感，不含LLM）
.venv\Scripts\python.exe manage.py analyze_hot

# AI 分析 + LLM 趋势摘要（需 .env 配置 DeepSeek API）
.venv\Scripts\python.exe manage.py analyze_hot --all

# 指定平台
.venv\Scripts\python.exe manage.py fetch_hot --platform douyin
.venv\Scripts\python.exe manage.py analyze_hot --platform douyin

# Django shell 查询（-X utf8 避免 GBK 报错）
.venv\Scripts\python.exe -X utf8 manage.py shell

# 数据库直接操作
.venv\Scripts\python.exe -X utf8 manage.py dbshell

# 创建管理员
.venv\Scripts\python.exe manage.py createsuperuser

# 启动后端（Django dev server）
.venv\Scripts\python.exe manage.py runserver 0.0.0.0:8000

# 启动前端
cd frontend && npm run dev
```

## 抓取机制

`ThreadPoolExecutor` 并发抓取 6 个平台，约 5-10 秒完成。

### 数据源

| 平台 | Slug | 数据源 | 方法 | 可靠性 |
|------|------|--------|------|--------|
| 抖音 | douyin | iesdouyin.com API | JSON | ⚠️ label 字段映射热度（3=热, 5=爆） |
| 微博 | weibo | weibo.com API | JSON | ⚠️ word_scheme 常为 #hashtag# 格式 |
| 头条 | toutiao | toutiao.com API | JSON | ✅ ClusterId 做 URL 稳定 |
| 小红书 | xiaohongshu | xiaohongshu.com/explore | 页面 __INITIAL_STATE__ | ⚠️ explore 页非实时热榜，likedCount 需解析"万" |
| 央视新闻 | cctv | news.cctv.com | HTML/lxml | ⚠️ 无热度值，XPath 需 `//a[@href]` 全量提取 |
| 油管 | youtube | AnySearch CLI | 搜索回退 | ❌ 数据质量不稳定，仅列出趋势工具链接 |

### 关键实现细节

- **去重策略**：每次抓取先 `HotArticle.objects.filter(platform=p).delete()` 删除该平台全部旧数据，再 `create` 导入新数据。用 `seen_urls` set 防止同批次重复 URL。
- **线程安全**：每个抓取函数使用模块级 `httpx.Client`（单例，线程不安全问题待处理，当前并发未触发）
- **enumerate 切片**：必须 `enumerate(list[:10])` 而不是 `enumerate(list)[:10]`（后者会 TypeError）
- **微博 URL**：`word_scheme` 字段常返回 `#话题#` 格式（非 URL），必须校验 `scheme.startswith('http')` 否则用搜索链接

### 各平台抓取器注意事项

**抖音**：API 返回 `{word, hot_value, label}` 三字段，无 `position` 和 `share_url`。用 enumerate 索引兜底 position，label 映射热度标签。
**微博**：`word_scheme` 可能是 `#话题#` 格式，必须校验后 fallback 到 `https://s.weibo.com/weibo?q={word}`。
**小红书**：explore 页面返回的是推荐/精选内容，非实时热榜。`likedCount` 可能是 `"1.5万"` 字符串。
**央视新闻**：宽松 XPath `//a[@href]` 抓取，过滤 `javascript:`/`mailto:` 等无效链接，title 长度需 ≥ 8。
**油管**：AnySearch 回退，仅返回趋势分析工具链接，非真实热门视频。

## AI 分析

### 1. 关键词提取（jieba TF-IDF）

- 使用 jieba.analyse.extract_tags 做 TF-IDF 提取
- **120+ 停用词**：含中文虚词、时间词、平台名（抖音/微博…）、英文干扰词（hot/new/trending）、jieba 分词碎片（致肝/不论/哪些）
- 每篇文章提取 5-8 个关键词
- 平台级关键词单独展示（不混入文章关键词，避免污染）

### 2. 情感分析（词典匹配）

- **正面词 109 个**：含业绩词（增长/夺冠/突破）、情感词（骄傲/治愈/逆袭）、事件词（发布/亮相/开通）
- **负面词 106 个**：含体育词（出局/淘汰/惨败）、安全词（坠毁/枪击/遇难）、社会词（被查/断供/瘫痪）
- 计数比较 → positive/negative/neutral

### 3. LLM 趋势摘要（可选，需 --all 参数）

- 后端：DeepSeek API（OpenAI 兼容接口，`deepseek-chat` 模型）
- 配置：`.env` 中 `AI_LLM_ENABLED=True` + `AI_LLM_API_KEY=sk-...`
- 生成内容：
  - **6 个平台趋势摘要**：存到各平台 Top1 文章的 `ai_summary` 字段
  - **跨平台洞察**：存到最低热度文章的 `ai_summary` 字段（避免被平台摘要覆盖）
- 前端展示：TrendSidebar 组件通过 `/api/trends/` 获取并显示

### 4. 分析流程

```
fetch_hot → 清空旧数据 → 导入新数据 → analyze_hot → jieba 关键词+情感
                                                      └→ --all → LLM 趋势摘要
                                                      
点击刷新按钮 → fetch_hot → analyze_hot → 飞书推送（全自动）
```

**重要**：`fetch_hot` 会清空 AI 分析数据！必须紧接 `analyze_hot`。

## 飞书集成

### 环境
- lark-cli v1.0.56 已配置（注意：npm 注册表可能超时，更新不成功不影响使用）
- 飞书用户：ou_5f84f06d0df562e08ba82c33bc047982（马俊）

### 推送机制

点击前端的 🔄 刷新按钮 → 调用 `/api/refresh/` → 自动执行：
```
fetch_hot → analyze_hot → 生成 Markdown → lark-cli 推送到飞书
```
所有步骤串联在 `myapp/views.py` 的 `refresh_data` 视图中，一次点击即可完成。

推送格式：全平台 Top3 Markdown 速报，含可点击链接和热度值。

### 飞书用户 ID 配置

`FEISHU_USER_ID` 常量定义在 `myapp/views.py` 顶部，如需更换推送目标用户，修改此处。

### 发送命令（手动调试）
```bash
# 从文件发送
lark-cli im +messages-send --user-id ou_5f84f06d0df562e08ba82c33bc047982 --markdown "$(cat feishu_report.md)"

# 查看消息历史
lark-cli im +chat-messages-list --chat-id oc_7bbd9a4b2d36314240d90c858bbab827 --sort desc --page-size 5
```

## API 端点

| 端点 | 方法 | 认证 | 说明 |
|------|------|------|------|
| /api/platforms/ | GET | 无 | 平台列表 |
| /api/articles/ | GET | 无 | 文章列表（搜索/过滤/排序/分页） |
| /api/articles/<id>/ | GET | 无 | 文章详情（含 ai_keywords/sentiment/summary） |
| /api/trends/ | GET | 无 | AI 趋势概览（关键词云+情感分布+LLM摘要+Top5文章） |
| /api/trends/?platform=douyin | GET | 无 | 单平台趋势概览 |
| /api/refresh/ | POST | Token | 触发刷新（fetch_hot → analyze_hot → 飞书推送，超时 120s） |
| /api/analyze/ | POST | Token | 触发 AI 分析 |
| /api/auth/register/ | POST | 无 | 注册 |
| /api/auth/login/ | POST | 无 | 登录 |

### /api/trends/ 响应结构
```json
{
  "platform": null,
  "analyzed_count": 20,
  "top_keywords": ["伊朗队", "出局", "充电", ...],
  "sentiment": {"positive": 3, "negative": 1, "neutral": 16},
  "trend_summaries": [
    "[Cross] 各平台热点差异明显...",
    "[头条] 当前头条平台热点集中在...",
    "[抖音] 当前抖音热点呈现...",
    ...
  ],
  "articles": [...]  // Top5 文章
}
```

## 前端超时配置

`frontend/src/api/index.js` 中 axios 超时设置：

| 接口 | 超时 | 原因 |
|------|------|------|
| 全局默认 | 30s | 普通 CRUD 请求 |
| `/api/refresh/` | 60s | 6 平台并发抓取，网速慢时需更久 |
| `/api/analyze/` | 120s | jieba 分词 + LLM API 调用 |

`/api/refresh/` 后端超时为 120s（Django subprocess timeout）。

## 已知问题 & 修复记录

### 2026-06-28 修复

| 问题 | 根因 | 修复 |
|------|------|------|
| 微博 URL 是 `#hashtag#` 假链接 | `word_scheme` 返回话题标签非 URL | 校验 `http` 前缀，否则用搜索链接 |
| 抖音 `position` 缺失 | API 不返回 `position` 字段 | enumerate 索引兜底，`label` 映射热度 |
| 央视新闻只抓 4 条 | XPath `//h3//a` 过于严格 | 改为 `//a[@href]` 全量提取 + 过滤 |
| `enumerate(list)[:10]` 报错 | enumerate 对象不可切片 | → `enumerate(list[:10])` |
| 榜单残留旧数据不更新 | `update_or_create` 保留下榜文章 | 每次抓取先 `delete()` 再 `create` |
| 同批次重复 URL | 央视首页多链指向同一 URL | `seen_urls` set 去重 |
| AI 趋势显示"暂无数据" | `trend_overview` 变量名 `articles` 漏改 | → `top_articles`，两处引用全部更新 |
| 跨平台洞察被平台摘要覆盖 | 先后存到同一 Top1 文章 | 跨平台洞察存到最低热度文章，平台摘要存到各自 Top1 |
| 关键词含 "hot/new/头条" 等干扰 | 停用词不够 + 平台关键词混入文章 | 停用词扩至 120+、平台关键词独立展示不混入 |
| 前端刷新超时 | 全局 axios timeout 仅 10s | 全局→30s，refresh→60s，analyze→120s |

### 通用注意事项

- Python 用 `.venv\Scripts\python.exe -X utf8` 避免 GBK 编码报错
- `requirements.txt` 不含 `jieba` 的已知问题已修复
- batch 文件必须 CRLF 换行（不是 LF）
- `start.bat` 不嵌套 cmd /k 引号
- 飞书 Markdown 会被转为 post 格式，不支持表格
- 油管数据质量不稳定（AnySearch 回退，返回工具链接非真实视频）
- Django 6.0.6 + Python 3.13.7
- LLM 配置：DeepSeek API (`deepseek-chat`)，OpenAI 兼容接口
- `trend_overview` 返回的 `trend_summaries` 来自所有有 `ai_summary` 的文章（非仅 Top20）
- 变量重命名后必须检查整个函数的所有引用（Python 没有编译时检查）
