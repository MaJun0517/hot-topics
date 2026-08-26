# 热点资讯 · 前端资讯平台重构设计规格

> 日期：2026-08-26 · 状态：已获用户批准 · 方案：C（前端重构 + ECharts + 少量后端端点）
> 范围：前端整体重构（Shell/首页/详情页/平台页/看板）+ 品牌改名 + 2 个后端新端点 + og:image 采集填充

## 1. 背景与目标

现有前端（P3 v2 UI）是「热点聚合工具」形态：200px 文字侧栏 + 顶栏平台标签 + 内容区 max 1360px；首页为「跨平台最热 top10 + 今日要闻 + 各平台热榜网格 + 右栏 AI 趋势解读」；详情页 780px 单栏。

本次重构目标（用户需求）：
1. **贴合资讯平台定位**：从「工具」转向「信息消费」产品，内容为主、看板为辅
2. **扩大内容区**：回收水平空间，内容区 max 从 1360 → 1600px，信息密度提升
3. **增加数据看板**：ECharts 图表化看板，首页集中 + 各页嵌入
4. **详情页重构**：双栏布局，扩大摘要正文为阅读主体，AI 解读移入右栏
5. **品牌改名**：每日热点 → **热点资讯**（覆盖热榜+新闻双模块）

## 2. 需求决策记录

| # | 决策点 | 结论 |
|---|--------|------|
| 1 | 产品形态 | 内容为主 + 看板为辅 |
| 2 | 内容区扩大方式 | 侧栏默认「图标+文字」168px（可收起为 64px 纯图标）+ 顶栏分类 tab + 内容 max 1600px |
| 3 | 看板落位 | 首页右栏 Bento 看板 + 各页嵌入 |
| 4 | 详情页形态 | 双栏：主栏阅读 + 右栏推荐/分析 |
| 5 | 实施方案 | C：前端重构 + ECharts + 后端端点（related / heat-history） |
| 6 | 卡片配图 | 要缩略图（og:image），缺图用平台色块渐变占位 |
| 7 | 品牌名 | 热点资讯 |
| 8 | 信息流卡片 | A：列表式缩略图（高密度） |
| 9 | 看板卡组织 | Bento 错落，置于首页右栏内 |
| 10 | 动画 | 增加：微交互/入场/图表/KPI/路由过渡（CSS 实现，零新依赖） |

## 3. 品牌与信息架构

- 品牌名：**热点资讯**（logo 🔥 热点资讯）
- 顶栏分类 tab：`🔥 资讯总览` | 微博 | 百度 | 抖音 | B站 | `📰 要闻`（横向可滚动）
- 侧栏首页入口：「热点资讯」（原名「热点浏览」）
- 路由不变：`/`（首页）· `/platform/:slug` · `/article/:id` · `/ai` · `/collection` · `/news`
- 页面标题：`/` → 资讯总览，平台页 → 平台名 热榜，其余沿用

## 4. App Shell 与导航

`frontend/src/components/MainLayout.vue` 重构：

- **侧栏**：默认宽 **168px**，`图标 + 文字` 导航（热点资讯/今日要闻/AI 工作台/一键采集/采集状态/设置）；可折叠为 **64px** 纯图标（保留现有 localStorage 持久化 `hot-topics-sidebar`）。移动端抽屉行为沿用
- **顶栏**：品牌 + 分类 tab（资讯总览/各平台/要闻），平台标签从「居中一行」改为**顶栏横向 tab 条**，可横向滚动
- **内容区**：`shell-content` max-width 提到 **1600px**（首页）；padding 收窄
- 导航/系统图标 emoji → **SVG（lucide-vue-next）**；平台 glyph（微博💬/百度🔎/抖音🎵/B站）保留（DB 品牌标记）

## 5. 首页（内容为主 + 看板为辅）

`frontend/src/views/HomeView.vue` 重构：

- **总览条增强**（`StatsStrip`）：KPI + 迷你走势——今日热点 / 接入平台 / 源正常（绿色）/ 总热度 / 今日新增（琥珀 `#D97706`）
- **左主栏**：
  - 跨平台最热信息流：**列表式缩略图卡片**（`FeedCard`），每行：左缩略图（og:image，缺图平台色块渐变占位）+ 标题 + 摘要（≤2 行截断）+ 平台标签/热度/关键词
  - 今日要闻：官方要闻列表，样式与新令牌对齐（保持独立区块）
  - 各平台热榜：更宽网格（grid 列宽放宽，一屏更多条目）
- **右栏**（约 320px）：**Bento 看板**（`DashboardPanel`）
  - 大格：热度总趋势（近 7 日，`heat-history` 端点，ECharts 面积折线）
  - 小格：平台对比（分组柱状）· 情感分布（环形，附文字比例）· 关键词云（词云）
  - AI 趋势解读（摘要/关键词/情感）作为看板卡之一保留

## 6. 详情页（双栏）

`frontend/src/views/DetailView.vue` 重构：

- **左主栏**（约 720px 阅读宽度）：
  - 面包屑返回 ← 资讯总览 · 平台徽章 + 琥珀色热度
  - 大标题（24px/700/行距1.4）→ 元信息（时间·平台·上榜时长，底部细分隔线；「上榜时长」由 `first_seen_at` 派生，无阅读量字段故不展示）
  - **摘要正文扩大**：15px / 行距 2 / 深灰 `#334155`，为阅读主体
  - 热度轨迹大图（ECharts 面积图 + 渐变 + 上升/下降/平稳标签）· 原文链接（主按钮）+ 复制标题（次按钮）
- **右栏**（约 300px）：
  - **AI 解读置顶**（浅紫底卡：关键词 chips + 情感徽章 + AI 趋势解读）
  - 同平台热榜 Top5（当前篇高亮，`/articles?platform=`）
  - 相关热点（后端 `/articles/<id>/related/`）
  - 独立「热门关键词」卡不再单独出现（AI 解读已含关键词）

## 7. 平台页 / 要闻页 / 采集页

- **平台页**（`PlatformView`）：平台热榜列表（FeedCard 列表式）+ 右栏平台级 Bento 看板（该平台趋势/情感/关键词）
- **要闻页**（`NewsView`）：官方要闻流，样式与新令牌统一；来源标签保留
- **采集页**（`CollectionView`）：源健康 + 上升话题，样式对齐新令牌（不加图表，沿用列表）

## 8. 数据看板（Bento + ECharts）

- **封装**：`charts/BaseChart.vue`（统一 ECharts 初始化 / resize / 深浅色主题 / animation 400ms）+ `charts/LineChart.vue` / `DonutChart.vue` / `BarChart.vue` / `WordCloud.vue`
- **看板卡容器**：`DashboardPanel`（白卡 + 边框 + 圆角 + 左上图标标题）
- **图表类型**（按设计库 chart 规范）：
  - 热度总趋势 → 面积折线（`heat-history`）
  - 平台对比 → 分组柱状
  - 情感分布 → 环形（≤3 类，附文字比例，不依赖颜色传达）
  - 关键词 → 词云
- 全部图表自动适配深色模式（ECharts theme + 令牌）

## 9. 信息流卡片（FeedCard）

- 布局：横排——左缩略图 `88×64`，右标题（13px/700/单行省略）+ 摘要（11px/≤2行）+ 标签行（平台 tag + 琥珀热度 + 关键词）
- 缺图：`onerror` 回落为**平台色块渐变**（用 platform.color 派生）占位
- hover：lift `y:-2` + `scale:1.01` + 边框/浅影（200ms）；点击进入详情

## 10. 视觉系统（设计令牌）

基于 ui-ux-pro-max 设计系统（Newsletter/Content-First + Flat + 蓝主色 + 琥珀强调）：

`frontend/src/assets/styles/variables.css` 调整：
- **新增琥珀强调** `--color-heat: #D97706`（热度/上升/新增高亮），深色模式用 `#FBBF24`
- 背景 `--bg-primary: #f8fafc`（微调）；去阴影化（`--shadow-card` 减淡，改用边框分区）
- 字号层级强化：节标题 18→20px，详情标题 24px，正文行高 1.6–1.75（正文）／2（详情摘要）
- 系统字体栈沿用（不引外部字体，避免被墙）；`prefers-reduced-motion` 关闭动画
- 图标：新增 `lucide-vue-next` 替换导航/系统 emoji；平台 glyph 保留

## 11. 动画系统

原则：微交互 150-300ms · 入场 300-450ms · 只动 transform/opacity · 尊重 `prefers-reduced-motion` · 无装饰性动画

| 动画 | 触发 | 规格 |
|------|------|------|
| 路由过渡 | 切换 | Vue `<Transition>` fade + 8px 位移，200ms |
| FeedCard hover | 悬停 | lift `y:-2`+`scale:1.01`+浅影，200ms power1.out；按压 `scale:0.98` |
| 看板卡入场 | 滚动进入 | IntersectionObserver → opacity 0→1 + `y:12→0`，300ms，stagger 0.05s |
| 图表动画 | 数据加载 | ECharts 内置：描画/生长/展开，400ms |
| KPI 数字 | 加载 | count-up，400ms ease-out |
| 顶栏 sticky | 滚动 | 滚动后出现底边阴影（CSS） |

**实现**：纯 CSS + Vue Transition + ECharts 内置 + 两个 composable（`useCountUp` / `useScrollReveal`，基于 IntersectionObserver）。**零新依赖**。

## 12. 后端改动

`HotArticle.cover_image` **字段已存在**，无需迁移。

1. **og:image 填充**：采集入库时尽力抓取 `og:image` 填入 `cover_image`（失败不报错、不阻塞该条）；序列化暴露 `cover_image`。NewsItem 无此字段，新闻卡片保持文字/来源标签风格
2. **新增 `GET /api/articles/<id>/related/`**：相关推荐。逻辑：取该文章 `ai_keywords` + 标题分词（分词复用 jieba，已有依赖），按关键词交集数排序 → 同平台加分 → 热度档相近加分，返回 Top N（默认 8，排除自身）。返回结构 `{results: [...]}` 复用文章序列化
3. **新增 `GET /api/heat-history/?days=7`**：按日聚合 `HeatSnapshot`。返回 `{days: N, points: [{date, count, total_heat, platforms: {slug: heat}}]}`，字段语义：`count`=当日采样到的上榜文章数，`total_heat`=当日所有文章热度之和，`platforms`=当日各平台热度之和（`slug → heat`）。供「热度总趋势」面积折线 + 平台对比（对比用最新日的 `platforms`）

## 13. 数据流

- **首页**：并行拉取 `platforms / articles(?ordering=-heat_score&page_size=30) / trends / collection-status / news-digest / heat-history(days=7)`；部分失败不阻塞整页
- **详情页**：并行 `article / related / articles?platform=同平台&page_size=5`
- **平台页**：并行 `platform 文章列表 / trends?platform=slug`

## 14. 错误处理

- 图片加载失败 → `onerror` 回落平台色块渐变
- 看板/接口失败 → 空态占位 + 轻微重试（图表组件空数据渲染占位文案）
- 单接口失败不阻塞整页（现有 try/catch 模式沿用）

## 15. 测试

- **后端**：两个新端点写 DRF 测试——`related`（排序/排除自身/空关键词回落同平台）、`heat-history`（按日聚合/空数据/时间窗）；`cover_image` 序列化字段测试；现有 167 测试保持通过
- **前端**：无单测基建，走**浏览器冒烟**（起服务走查 Shell/首页/详情/看板 + 深色模式 + 移动端断点）

## 16. 依赖变更

| 依赖 | 变更 |
|------|------|
| `echarts` | 新增（按需引入 core + LineChart/BarChart/PieChart/WordCloudChart） |
| `echarts-wordcloud` | 新增（词云） |
| `lucide-vue-next` | 新增（SVG 图标） |
| `gsap` | 不引入（动画 CSS 实现） |

## 17. 组件与文件清单（规划）

**前端新增/重构**
- `MainLayout.vue`（重构：侧栏 168px/64px + 顶栏 tab + 内容 1600px）
- `StatsStrip.vue`（增强：KPI + sparkline + count-up）
- `FeedCard.vue`（新：列表式缩略图卡片）
- `DashboardPanel.vue`（新：Bento 看板卡容器 + useScrollReveal）
- `charts/BaseChart.vue` + `LineChart` / `DonutChart` / `BarChart` / `WordCloud`（新）
- `composables/useCountUp.js` / `useScrollReveal.js`（新）
- `HomeView.vue`（重构：左信息流 + 右 Bento 看板）
- `DetailView.vue`（重构：双栏）
- `PlatformView.vue`（重构：FeedCard 列表 + 平台看板）
- `NewsView.vue` / `CollectionView.vue`（样式对齐）
- `api/index.js`（新增 `getRelated(id)` / `getHeatHistory(days)`）
- `variables.css`（令牌：琥珀强调、背景、字号）

**后端**
- 采集链路：og:image 填充 `cover_image`
- 序列化器：暴露 `cover_image`
- views/urls：`/api/articles/<id>/related/`、`/api/heat-history/`
- tests：新端点 DRF 测试
