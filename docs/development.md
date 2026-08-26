# 开发指南

## 环境要求

- Python 3.12+（项目用 3.13.7，已内置 `.venv`）
- Node.js 18+ / npm 9+
- PostgreSQL 18（本地服务，见下）
- Windows 10/11

## 启动

```bash
# 一键启动（自动装依赖 + migrate + 起前后端）
start.bat

# 手动
.venv\Scripts\python.exe manage.py runserver 0.0.0.0:8000   # 后端
cd frontend && npm run dev                                    # 前端（端口 5175）
```

访问：前端 `http://localhost:5175`、API `http://localhost:8000/api/`、后台 `http://localhost:8000/admin/`。

## 新环境初始化

1. 在 PostgreSQL 建独立库/账号（不碰其它项目库）：
   ```sql
   CREATE USER hot_topics WITH PASSWORD 'xxx' CREATEDB;
   CREATE DATABASE hot_topics OWNER hot_topics;
   ```
2. `cp .env.example .env`，编辑 `.env`（DATABASE_URL / SECRET_KEY / AI_LLM_* / FEISHU_USER_ID / CORS_ORIGINS）
3. 迁移 + 初始化 + 建管理员：
   ```bash
   .venv\Scripts\python.exe manage.py migrate
   .venv\Scripts\python.exe manage.py seed_platforms
   .venv\Scripts\python.exe manage.py seed_sources
   .venv\Scripts\python.exe manage.py createsuperuser
   ```

## 常用命令

```bash
# 抓取热榜（微博/百度/抖音/B站，upsert + 下榜删除）
.venv\Scripts\python.exe manage.py fetch_hot
.venv\Scripts\python.exe manage.py fetch_hot --source douyin-hot

# 新闻漏斗（官方源 → NewsItem + 每日要闻）
.venv\Scripts\python.exe manage.py fetch_news
.venv\Scripts\python.exe manage.py news_digest              # 重跑要闻精筛（不重采）
.venv\Scripts\python.exe manage.py news_digest --push        # 同时推飞书

# Playwright 登录会话（抖音/知乎等需登录的源；采集时勿挂代理/梯子）
.venv\Scripts\python.exe manage.py login_session douyin-hot

# 手动 AI 分析（jieba 关键词+情感，已移出采集链路；待重新设计）
.venv\Scripts\python.exe manage.py analyze_hot
.venv\Scripts\python.exe manage.py analyze_hot --all        # 含 LLM 趋势摘要

# 初始化平台/数据源（幂等）
.venv\Scripts\python.exe manage.py seed_platforms
.venv\Scripts\python.exe manage.py seed_sources

# Django shell / dbshell（-X utf8 避免 GBK 报错）
.venv\Scripts\python.exe -X utf8 manage.py shell
.venv\Scripts\python.exe -X utf8 manage.py dbshell
```

## 测试 & 代码检查

```bash
# 全部测试（167 个：模型 / API / 采集后端池 / 热榜解析 / 编排 / 上升话题 / 新闻漏斗 / AI 工作台）
.venv\Scripts\python.exe manage.py test myapp.tests

# 单个测试类（如解析 likedCount 的"万"格式）
.venv\Scripts\python.exe manage.py test myapp.tests.test_collectors_base.ParseLikedCountTest

# AI 工作台测试（审批流 E2E / 多轮对话 / SSE 端点）
.venv\Scripts\python.exe manage.py test myapp.tests.test_ai_api.AiApprovalE2ETest myapp.tests.test_ai_agent_multi_turn

# 后端 Lint（ruff，requirements.txt 未含，需 python -m pip install ruff）
.venv\Scripts\python.exe -m ruff check myapp/ myproject/

# 前端构建检查
cd frontend && npm run build
```

> 注意：`pip.exe` 启动器可能损坏，用 `python -m pip` 代替；国内网络用镜像 `-i https://pypi.tuna.tsinghua.edu.cn/simple`。

## 前端交互行为

### 排行榜视图（display_type=ranked，如微博、头条）
- 首次加载 10 条，默认只展示前 3 条
- 超过 3 条时显示"展开全部 N 条 ▼"按钮（纯文字，无边框），点击变"收起 ▲"
- 切换平台自动重置为折叠状态

### 信息流视图（display_type=feed，如小红书、抖音）
- 首次加载 10 条（2 列网格）
- 滚动到底部自动加载下一页（IntersectionObserver，提前 200px 触发）
- 底部哨兵显示"加载中..."或"下拉加载更多"
- 切换平台自动重置分页

### 聚合首页 / 平台页
- `/`（热点总览）：数据概览条（今日热点/接入平台/最近采集/数据源健康）+ 今日跨平台最热 Top10 + 各平台热榜卡片 + AI 趋势解读
- `/platform/:slug`：单平台热榜（ranked 前 3 展开）/ 信息流（feed 无限滚动）；顶栏标题显示当前平台名

### 平台标签（PlatformTabs）
- 位于**顶栏**（仅首页/平台页显示），紧凑版，前置「热点总览」标签
- 点击平台标签 → 跳 `/platform/:slug`；点击热点总览 → 回 `/`

### 深色模式
- `html[data-theme=dark]` 令牌覆盖，全站生效；切换入口在侧栏左下角「设置 → 系统设置」；localStorage 持久化（`hot-topics-theme`）

### 导航（App Shell）
- 左导航（可收起为 64px rail）：热点浏览（/）· AI 工作台（/ai）· 一键采集（触发 `/api/refresh/`）· 采集状态（/collection）· 设置（左下角弹窗）
- 顶栏：页面标题 + 平台标签（首页/平台页）；移动端侧栏折叠（汉堡按钮）
- 设置弹窗：系统设置（深色模式）+ 账号管理（登录/注册/退出）
- 全站匿名可用；登录可选（AI 工作台会话归属个人账号）

## AI 工作台开发

- **前端**：`frontend/src/views/WorkbenchView.vue`（三栏：会话侧栏/对话区/详情栏）+ `components/chat/*`（DeepDivingStatus 深潜状态 / StatsLine 统计行 / TurnTail 回合尾部 / DetailsPanel 详情·编排日志 / 工具卡 / 审批卡 / 图表卡 / 报告卡 / 输入框）；SSE 客户端在 `frontend/src/api/ai.js`（fetch + ReadableStream，POST 带 Token 头，未登录不带头）。
- **冒烟**（需 `.env` 配 `DEEPSEEK_API_KEY`）：
  ```bash
  curl -N -H "Authorization: Token <token>" -H "Content-Type: application/json" \
    -X POST http://localhost:8000/api/ai/conversations/1/stream/ \
    -d '{"message":"今天微博最热的话题是什么？","model":"fast"}'
  ```
  观察 `assistant_delta` / `tool` / `done`；写工具触发 `approval_required` → `POST /api/ai/approvals/:id/resolve/ {"approve":true}` 续跑。
- **要点**：Windows 下流式协程用 `SelectorEventLoop`（psycopg async 不兼容 Proactor）；每请求独立事件循环 + `close_loop_graph` 关连接；异步路径里同步 ORM 一律走 `_run_sync`（asyncio.to_thread），否则真实服务器抛 `SynchronousOnlyOperation`。
