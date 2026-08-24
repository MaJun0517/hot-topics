# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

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
hot-topics/
├── start.bat              # 一键启动脚本
├── db.sqlite3             # 【遗留】迁移前 SQLite 库，现使用 PostgreSQL 18（本地服务）
├── .env                   # 环境变量（SECRET_KEY, DEBUG, DATABASE_URL, AI_LLM_*, FEISHU_USER_ID）
├── requirements.txt       # Python 依赖（含 psycopg[binary]）
├── manage.py              # Django 入口
├── myproject/             # Django 项目配置
│   ├── settings.py        # 数据库、CORS、DRF、日志、AI 配置
│   └── urls.py            # 根路由（/ → 5173, /admin/, /api/）
├── myapp/                 # Django 应用
│   ├── models.py          # Platform + HotArticle 模型
│   ├── views.py           # API 端点（认证、刷新/AI 分析编排、趋势概览）
│   ├── serializers.py     # DRF 序列化器
│   ├── urls.py            # API 路由
│   ├── services/
│   │   ├── scrapers/      # 数据采集器（每平台一模块，暴露 fetch() → ScrapedItem）
│   │   │   ├── base.py    # ScrapedItem 数据结构 + 共享 HTTP session + 解析工具
│   │   │   ├── douyin.py, weibo.py, toutiao.py, xiaohongshu.py, cctv.py, youtube.py
│   │   │   └── __init__.py # SCRAPER_REGISTRY（slug → fetch 函数）
│   │   ├── ingest.py      # 编排层：fetch_all / analyze_all / run_refresh（进程内，无 subprocess）
│   │   ├── feishu.py      # 飞书推送（速报渲染 + lark-cli 路径探测 + 发送）
│   │   └── ai.py          # jieba 关键词 + 词典情感 + LLM 摘要（配置统一读 settings）
│   └── management/commands/
│       ├── fetch_hot.py   # 薄包装 → ingest.fetch_all()
│       ├── analyze_hot.py # 薄包装 → ingest.analyze_all()
│       └── seed_platforms.py # 幂等初始化 6 平台配置（新库引导）
└── frontend/              # Vue 3 + Vite 前端
    ├── vite.config.js     # /api → :8000 代理
    └── src/
        ├── App.vue        # 根组件（Header + Router + Footer）
        ├── api/index.js   # Axios 封装（8 个 API 函数 + Token 拦截器 + 差异化超时）
        ├── views/
        │   ├── HomeView.vue    # 首页（平台标签+刷新按钮+文章列表/网格+分页+AI侧栏）
        │   └── DetailView.vue  # 文章详情（含 AI 分析面板）
        └── components/    # 10 个组件
            ├── AppHeader.vue    # 顶部导航（logo+首页+刷新+登录/注册，关于/联系已移至页脚）
            ├── AppFooter.vue    # 页脚（关于+联系+版权）
            ├── PlatformTabs.vue # 平台切换标签（sticky 固定在 header 下方）
            ├── ArticleList.vue  # 排行榜列表（默认显示前3，展开/收起切换）
            ├── ArticleCard.vue  # 排行卡片
            ├── FeedGrid.vue     # 信息流网格（2列+无限滚动哨兵）
            ├── FeedCard.vue     # 信息流卡片
            ├── TrendSidebar.vue # AI 趋势解读（关键词云+情感分布+LLM摘要）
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
| hot_level | IntegerField | 热度等级（0普通/3热/5爆，抖音 label 结构化，不再用 emoji 文本判断） |
| summary | TextField | 摘要 |
| cover_image | URLField | 封面图 |
| ai_keywords | JSONField(list) | AI 提取的关键词（每篇最多 8 个） |
| ai_sentiment | CharField(10) | positive/negative/neutral |
| ai_summary | TextField | LLM 生成的趋势摘要（含跨平台洞察） |
| ai_summary_type | CharField(20) | 摘要类型（platform/cross，替代 `[Cross]` 前缀协议，兼容旧数据） |
| ai_analyzed_at | DateTimeField | AI 分析时间 |
| published_at | DateTimeField | 发布时间 |
| created_at | DateTimeField | 入库时间 |

## 常用命令

```bash
# 项目目录
cd "C:\Users\Ma191\Desktop\hot-topics"

# 抓取最新热点（upsert + 下榜删除，保留仍在榜文章的 id 与 AI 分析）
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

# 初始化平台配置（新库/迁移后必跑）
.venv\Scripts\python.exe manage.py seed_platforms

# 创建管理员
.venv\Scripts\python.exe manage.py createsuperuser

# 启动后端（Django dev server）
.venv\Scripts\python.exe manage.py runserver 0.0.0.0:8000

# 启动前端
cd frontend && npm run dev
```

## 测试 & 代码检查

后端测试（Django TestCase，位于 `myapp/tests/`，覆盖模型、API、抓取器解析函数）：

```bash
# 全部测试
.venv\Scripts\python.exe manage.py test myapp.tests

# 单个测试类（如解析 likedCount 的 "万" 格式）
.venv\Scripts\python.exe manage.py test myapp.tests.test_scrapers.ParseLikedCountTest

# 单个测试方法
.venv\Scripts\python.exe manage.py test myapp.tests.test_api.PlatformAPITest.test_list_platforms
```

后端 Lint（CI 用 ruff，`requirements.txt` 未含，需 `pip install ruff`）：

```bash
.venv\Scripts\python.exe -m ruff check myapp/ myproject/
```

前端构建检查（CI 跑 `npm ci && npm run build`）：

```bash
cd frontend && npm run build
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

- **入库策略**：`ingest.save_items()` 按 `(platform, source_url)` upsert + 下榜删除。保留仍在榜文章的 id 与 AI 分析字段，只有真正下榜才清理；返回值 (created, updated) 均真实有效。用 `seen_urls` set 防止同批次重复 URL。
- **采集器接口**：每个平台模块暴露 `fetch() -> list[ScrapedItem]`，注册到 `scrapers.SCRAPER_REGISTRY`。新增平台只需新增模块 + 注册，上层（ingest/命令/API）无需改动。
- **共享 HTTP 客户端**：`scrapers.base.SESSION`（httpx.Client 单例），连接池可被并发线程复用。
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
  - **6 个平台趋势摘要**：存到各平台 Top1 文章的 `ai_summary` 字段，`ai_summary_type='platform'`
  - **跨平台洞察**：存到最低热度文章的 `ai_summary` 字段（避免被平台摘要覆盖），`ai_summary_type='cross'`
- 前端展示：TrendSidebar 组件通过 `/api/trends/` 获取并显示

### 4. 分析流程

```
fetch_hot → upsert 入库 → analyze_hot → jieba 关键词+情感
                                          └→ --all → LLM 趋势摘要
                                                      
点击刷新按钮 → /api/refresh/ → ingest.run_refresh()（进程内编排）→ 飞书推送
```

**重要**：`fetch_hot` 采用 upsert，不会清空仍在榜文章的 AI 分析字段；但新入库文章需 `analyze_hot` 补充 AI 分析。

## 飞书集成

### 环境
- lark-cli v1.0.56 已配置（注意：npm 注册表可能超时，更新不成功不影响使用）
- 飞书用户：ou_5f84f06d0df562e08ba82c33bc047982（马俊）

### 推送机制

点击前端的 🔄 刷新按钮 → 调用 `/api/refresh/` → 自动执行：
```
ingest.run_refresh() → fetch_all → analyze_all(含LLM) → feishu.push_report
```
编排在 `myapp/services/ingest.py`，视图进程内直接调用（**不再通过 subprocess 重入 Django**）。

推送格式：6 平台各取 Top5，含排名、可点击链接、热度值（万）。
- 有热度数据：`🔥` + 热度（如 `🔥 1208.2万`）
- 抖音 label=5（爆）：`💥爆` 替代 `🔥`
- 无热度数据（央视/油管）：`📡` 不显示数字
- 日期标注在标题行
- 如有 AI 摘要则在末尾附加"🤖 AI 趋势洞察"区块
- refresh 流程跑 `analyze_hot --all` 以生成 LLM 趋势摘要（超时 300s）

### lark-cli 路径解析

`services/feishu.py` 的 `_resolve_lark()` 使用 `shutil.which('lark-cli')` 解析完整路径后再调用 subprocess。
若未找到则回退检查 `%APPDATA%\npm\lark-cli.cmd`（Windows npm 全局目录）。
原因：Windows 上 Python `subprocess.run` 无法直接找到 npm 全局安装的 `lark-cli` 命令。

### 推送实现细节

**核心机制**：`node.exe` 直接调用 lark-cli 入口脚本（`run.js`），**严禁**通过 `.cmd` 包装器。
Windows 上 `cmd.exe` 会截断命令行参数中的换行符，导致 `--markdown` 只收到第一行。
直接调用 `node.exe` 可绕过此限制，多行内容完整传递。

bash 命令使用变量传递报告内容：
`content=$(cat "report.md"); node.exe run.js ... --markdown "$content"`

### 飞书用户 ID 配置

`FEISHU_USER_ID` 配置在 `.env`（读取为 `settings.FEISHU_USER_ID`），由 `services/feishu.py` 读取。
如需更换推送目标用户，修改 `.env` 中的 `FEISHU_USER_ID` 即可。速报文件保存到 `logs/feishu_report.md`（不再写项目根）。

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
| /api/refresh/ | POST | Token | 触发刷新（ingest.run_refresh()：抓取→AI分析(含LLM)→飞书推送，进程内） |
| /api/analyze/ | POST | Token | 触发 AI 分析（?llm=1 或 body.llm=true 时含 LLM 摘要） |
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
| `/api/refresh/` | 300s | 抓取并发 + LLM 摘要最多 ~7 次串行调用(每次≤30s)，前端超时必须覆盖后端最坏情况 |
| `/api/analyze/` | 120s | jieba 分词 + 可选 LLM API 调用 |

后端 `/api/refresh/` 进程内同步执行，最坏 ~5 分钟（LLM 串行）；真正解耦需改为后台任务/定时采集（后续优化项）。

## 前端交互行为

### 排行榜视图（display_type=ranked，如微博、头条）

- 首次加载 10 条，默认只展示前 3 条
- 超过 3 条时显示"展开全部 N 条 ▼"按钮（纯文字，无边框）
- 点击展开后按钮变为"收起 ▲"
- 切换平台时自动重置为折叠状态

### 信息流视图（display_type=feed，如小红书、抖音）

- 首次加载 10 条（2 列网格）
- 滚动到底部自动加载下一页（IntersectionObserver，提前 200px 触发）
- 底部哨兵显示"加载中..."或"下拉加载更多"
- 切换平台时自动重置分页

### 平台标签（PlatformTabs）

- `position: sticky; top: 56px; z-index: 99` 固定在 header 下方
- 滚动时始终可见，随时切换平台

### 刷新按钮

- 位于首页标题栏（平台图标和标题右侧），不在 header 中
- 点击触发 `/api/refresh/` → 抓取 + AI 分析 + 飞书推送 → 自动刷新页面

### 导航

- Header：Logo + 首页链接 + 刷新 + 登录/注册（无暗色模式，固定明亮冷色主题）
- Footer：关于 + 联系 + 版权信息

## 已知问题 & 修复记录

### 2026-08-24 架构重构

| 问题 | 修复 |
|------|------|
| 刷新/AI 分析通过 subprocess 重入 Django，依赖 CWD、阻塞 worker | 抽 `services/ingest.py` 编排层，视图进程内调用 `run_refresh()` / `analyze_all()`，彻底删除 subprocess |
| 抓取器逻辑全堆在 `fetch_hot.py` 命令里，与存储耦合 | 抽 `services/scrapers/` 采集器包（base + 每平台一模块 + 注册表），命令瘦身为薄包装 |
| 飞书推送 130 行章鱼函数在 views.py | 抽 `services/feishu.py`（渲染/路径探测/发送），`FEISHU_USER_ID` 移入 `.env` |
| LLM 配置双源读取（settings vs ai.py os.environ），默认值漂移 | ai.py 统一读 `settings.AI_LLM_*`，删除模块级独立默认值 |
| 抖音爆/热靠 `'💥' in summary` 字符串匹配 | `HotArticle.hot_level` 结构化字段（0/3/5），抓取器直接落库，feishu 按字段判断 |
| `[Cross]`/`[平台]` 前缀协议隐式耦合 | `ai_summary_type` 字段（platform/cross）分类，trend_overview 优先按字段查询（兼容旧前缀） |
| 抓取全量 delete→create，id 全变、AI 分析被清 | `save_items` 按 `(platform, source_url)` upsert + 下榜删除，保留 id 与 AI 分析 |
| 前端默认平台硬编码 'douyin' | 从 `platforms[0]` 推导；refresh 超时 60s→300s 对齐后端；后端分页默认 5→10 |
| 热度"万"格式化/解析写两套 | 收敛到 `scrapers.base.parse_liked_count` / `extract_heat_num`；AnySearch 路径改为 `settings.ANYSEARCH_CLI` |
| trend_overview 跨平台洞察从未真正置顶 | 修正守卫逻辑：先移除已存在条目再插入最前（测试抓出） |

### 2026-06-29 修复

| 问题 | 根因 | 修复 |
|------|------|------|
| 飞书推送不全，仅显示标题行 | Windows 上通过 `lark-cli.cmd`（cmd.exe 包装器）传多行参数会截断换行符 | 用 `node.exe` 直接调用 lark-cli 入口脚本 `run.js`，bash 变量传递内容，多行完整送达 |
| 飞书推送失败（lark-cli 未安装） | Windows 上 Python subprocess 找不到 npm 全局安装的 lark-cli | `shutil.which('lark-cli')` 解析完整路径 + `%APPDATA%\npm` 回退 |
| 飞书推送不区分抖音热/爆 | 推送格式统一用 🔥，未读取 summary 中的 label emoji | 检查 summary 含 `💥` 则显示 `💥爆`，否则 `🔥` |
| 排行榜显示 10 条太多 | 默认全量展示，首屏过长 | 默认显示前 3 条，展开按钮切换 |
| 信息流只加载 5 条 | page_size=5 且无分页 | page_size→10，IntersectionObserver 无限滚动 |
| 关于/联系占据 header 空间 | 次要页面不应在主导航 | 移至 AppFooter，header 只保留首页 |
| 平台标签滚动时消失 | 无 sticky 定位 | `position: sticky; top: 56px` 固定在 header 下方 |
| 刷新按钮位置不直观 | 在 header 右侧，与内容区分离 | 移至 HomeView 标题栏，紧邻平台名和文章数 |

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

- 数据库：**PostgreSQL 18**（本地服务 127.0.0.1:5432），独立库 `hot_topics`、独立账号 `hot_topics`（`DATABASE_URL` 在 `.env`）。库/账号建好后跑 `migrate` + `seed_platforms`
- `db.sqlite3` 是迁移前遗留文件，当前不用（未删，确认不再需要可删）
- Python 用 `.venv\Scripts\python.exe -X utf8` 避免 GBK 编码报错
- batch 文件必须 CRLF 换行（不是 LF）
- `start.bat` 不嵌套 cmd /k 引号
- 飞书 Markdown 会被转为 post 格式，不支持表格
- 油管数据质量不稳定（AnySearch 回退，返回工具链接非真实视频）
- Django 6.0.6 + Python 3.13.7
- LLM 配置：DeepSeek API (`deepseek-chat`)，OpenAI 兼容接口
- `trend_overview` 返回的 `trend_summaries` 来自所有有 `ai_summary` 的文章（非仅 Top20）
- 变量重命名后必须检查整个函数的所有引用（Python 没有编译时检查）
