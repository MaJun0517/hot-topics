<template>
  <div class="homepage">
    <!-- 顶部数据概览条（KPI + 迷你走势） -->
    <StatsStrip :stats="stats" :sparkline="sparkline" />

    <div class="home-layout">
      <!-- 左栏：聚合内容 -->
      <div class="main-col">
        <!-- 今日跨平台最热：列表式缩略图信息流 -->
        <section class="home-section">
          <div class="section-head">
            <h3 class="section-title">🔥 今日跨平台最热</h3>
          </div>
          <div v-if="!loaded" class="feed-list">
            <div v-for="i in 10" :key="i" class="sk-feed">
              <div class="skeleton sk-thumb"></div>
              <div class="sk-feed-body">
                <div class="skeleton sk-line" style="width:75%"></div>
                <div class="skeleton sk-line" style="width:100%"></div>
                <div class="skeleton sk-line" style="width:45%"></div>
              </div>
            </div>
          </div>
          <div v-else-if="hotList.length" class="feed-list">
            <FeedCard v-for="a in hotList" :key="a.id" :article="a" />
          </div>
          <div v-else class="empty">暂无热点数据，运行「一键采集」抓取</div>
        </section>

        <!-- 今日要闻（官方权威新闻） -->
        <section class="home-section">
          <div class="section-head news-head">
            <h3 class="section-title">📰 今日要闻</h3>
            <router-link to="/news" class="section-more">全部 ›</router-link>
          </div>
          <div v-if="!loaded" class="news-list">
            <div v-for="i in 5" :key="i" class="sk-news">
              <div class="skeleton sk-badge"></div>
              <div class="skeleton sk-line" style="width:58%"></div>
              <div class="skeleton sk-src"></div>
            </div>
          </div>
          <div v-else-if="digestHasItems" class="news-blocks">
            <div v-for="blk in digestBlocks" :key="blk.key" v-show="blk.items.length" class="news-sub">
              <h4 class="news-sub-title">{{ blk.title }}</h4>
              <ol class="news-list">
                <li v-for="n in blk.items.slice(0, 5)" :key="n.id" class="news-row">
                  <span class="news-imp" :class="{ hi: n.ai_importance >= 8 }">{{ n.ai_importance }}</span>
                  <a :href="n.source_url" target="_blank" rel="noopener" class="news-title">{{ n.title }}</a>
                  <span class="news-src">{{ n.source_name }}</span>
                  <span v-if="n.cluster_size > 1" class="news-cluster">{{ n.cluster_size }}篇同题</span>
                </li>
              </ol>
            </div>
          </div>
          <div v-else class="empty">暂无资讯，运行「一键采集」后这里会出现每日要闻</div>
        </section>

        <!-- 各平台热榜 -->
        <section class="home-section">
          <div class="section-head">
            <h3 class="section-title">📊 各平台热榜</h3>
          </div>
          <div v-if="!loaded" class="platform-grid">
            <div v-for="i in 4" :key="i" class="sk-card">
              <div class="skeleton sk-card-head"></div>
              <div v-for="j in 4" :key="j" class="skeleton sk-card-row"></div>
            </div>
          </div>
          <div v-else class="platform-grid">
            <div v-for="p in platformCards" :key="p.slug" class="platform-card">
              <router-link :to="`/platform/${p.slug}`" class="pc-head">
                <span class="pc-icon">{{ p.icon }}</span>
                <span class="pc-name">{{ p.name }}</span>
                <span class="pc-more">›</span>
              </router-link>
              <ol v-if="p.items.length" class="pc-list">
                <li v-for="(a, i) in p.items" :key="a.id" class="pc-row" @click="goArticle(a)">
                  <span class="pc-rank">{{ i + 1 }}</span>
                  <span class="pc-title">{{ a.title }}</span>
                  <span class="pc-heat">{{ fmtHeat(a.heat_score) }}</span>
                </li>
              </ol>
              <div v-else class="pc-empty">暂无数据</div>
            </div>
          </div>
        </section>
      </div>

      <!-- 右栏：Bento 数据看板 -->
      <div class="side-col">
        <AiTrendCard :data="trends" />
        <div class="bento">
          <div class="bento-big">
            <DashboardPanel title="热度总趋势" icon="📈">
              <LineChart :data="heatTrendData" height="150px" />
            </DashboardPanel>
          </div>
          <div class="bento-cell">
            <DashboardPanel title="情感" icon="💭">
              <DonutChart :data="sentimentData" height="120px" />
            </DashboardPanel>
          </div>
          <div class="bento-cell">
            <DashboardPanel title="平台对比" icon="📊">
              <BarChart :categories="platformCompare.categories" :values="platformCompare.values" height="120px" />
            </DashboardPanel>
          </div>
          <div class="bento-wide">
            <DashboardPanel title="关键词云" icon="🔑">
              <WordCloud :words="wordCloudWords" height="120px" />
            </DashboardPanel>
          </div>
        </div>
      </div>
    </div>
  </div>
</template>

<script setup>
import { ref, computed, onMounted } from 'vue'
import { useRouter } from 'vue-router'
import api from '../api'
import { getPlatforms, getArticles, getNewsDigest, getTrends, getHeatHistory } from '../api'
import { getHomeCache, setHomeCache } from '../utils/homeCache'
import StatsStrip from '../components/StatsStrip.vue'
import FeedCard from '../components/FeedCard.vue'
import DashboardPanel from '../components/DashboardPanel.vue'
import AiTrendCard from '../components/chat/AiTrendCard.vue'
import LineChart from '../components/charts/LineChart.vue'
import DonutChart from '../components/charts/DonutChart.vue'
import BarChart from '../components/charts/BarChart.vue'
import WordCloud from '../components/charts/WordCloud.vue'

const router = useRouter()

const platforms = ref([])
const sources = ref([])
const globalArticles = ref([])
const newsDigest = ref({ official: [], tech: [] })
const totalCount = ref(0)
const loaded = ref(false)
const trends = ref(null)
const heatHistory = ref({ points: [] })
const addedToday = ref(0)
const totalHeat = ref(0)

// 缓存命中：setup 期同步初始化，首帧即内容（不闪骨架/空态）
const cached = getHomeCache()
if (cached) {
  platforms.value = cached.platforms
  sources.value = cached.sources
  globalArticles.value = cached.globalArticles
  totalCount.value = cached.totalCount
  trends.value = cached.trends
  heatHistory.value = cached.heatHistory
  newsDigest.value = cached.newsDigest
  addedToday.value = cached.addedToday
  totalHeat.value = cached.totalHeat
  loaded.value = true
}

// 今日要闻（官方权威新闻；科技板块已移除，与抖音热榜覆盖重叠）
const digestBlocks = computed(() => [
  { key: 'official', title: '🏛 官方要闻', items: newsDigest.value.official || [] },
])
const digestHasItems = computed(() => digestBlocks.value.some(b => b.items.length))

const stats = computed(() => ({
  total: totalCount.value,
  platformCount: platforms.value.length,
  lastCollected: lastCollectedText(),
  healthy: sources.value.filter(s => !s.last_result?.error).length,
  failing: sources.value.filter(s => !!s.last_result?.error).length,
  totalHeat: totalHeat.value,
  addedToday: addedToday.value,
}))

const hotList = computed(() => globalArticles.value.slice(0, 10))

// 按平台分组（每个平台取前 5），只显示 hot 分类平台
const platformCards = computed(() => {
  const map = {}
  for (const a of globalArticles.value) {
    const slug = a.platform_slug || a.platform
    if (!map[slug]) map[slug] = []
    if (map[slug].length < 5) map[slug].push(a)
  }
  return platforms.value
    .filter(p => p.category === 'hot')
    .map(p => ({ ...p, items: map[p.slug] || [] }))
})

// ---- 看板数据 ----
const sparkline = computed(() =>
  (heatHistory.value.points || []).map(p => ({ date: p.date.slice(5), value: p.total_heat }))
)
const heatTrendData = computed(() =>
  (heatHistory.value.points || []).map(p => ({ date: p.date.slice(5), value: p.total_heat }))
)
const platformCompare = computed(() => {
  const last = (heatHistory.value.points || []).at(-1)
  const pf = last?.platforms || {}
  return { categories: Object.keys(pf), values: Object.values(pf) }
})
const sentimentData = computed(() => {
  const s = trends.value?.sentiment
  if (!s) return []
  return [
    { name: '正面', value: s.positive || 0 },
    { name: '中性', value: s.neutral || 0 },
    { name: '负面', value: s.negative || 0 },
  ]
})
const wordCloudWords = computed(() =>
  (trends.value?.top_keywords || []).map((k, i) => ({ name: k, value: 100 - i * 5 }))
)

function platformName(slug) {
  return platforms.value.find(p => p.slug === slug)?.name || slug
}
function tagStyle(slug) {
  const p = platforms.value.find(x => x.slug === slug)
  if (!p?.color) return {}
  return { borderColor: p.color + '40', color: p.color }
}
function fmtHeat(h) {
  if (h == null) return '—'
  if (h >= 10000) return (h / 10000).toFixed(1) + '万'
  return String(h)
}
function lastCollectedText() {
  let max = null
  for (const s of sources.value) {
    if (s.last_collected_at && (!max || s.last_collected_at > max)) max = s.last_collected_at
  }
  if (!max) return '从未'
  const diff = Date.now() - new Date(max).getTime()
  const min = Math.floor(diff / 60000)
  if (min < 1) return '刚刚'
  if (min < 60) return `${min} 分钟前`
  const hr = Math.floor(min / 60)
  if (hr < 24) return `${hr} 小时前`
  return `${Math.floor(hr / 24)} 天前`
}
function goArticle(a) {
  router.push(`/article/${a.id}`)
}

function applyHomeData(data) {
  platforms.value = data.platforms
  sources.value = data.sources
  globalArticles.value = data.globalArticles
  totalCount.value = data.totalCount
  trends.value = data.trends
  heatHistory.value = data.heatHistory
  newsDigest.value = data.newsDigest
  addedToday.value = data.addedToday
  totalHeat.value = data.totalHeat
  loaded.value = true
}

async function fetchHomeData() {
  const [plat, col, arts, tr, hh] = await Promise.all([
    getPlatforms().catch(() => []),
    api.get('/collection-status/').then(r => r.data).catch(() => ({ sources: [] })),
    getArticles({ ordering: '-heat_score', page_size: 30 }).catch(() => ({ results: [], count: 0 })),
    getTrends(null).catch(() => null),
    getHeatHistory(7).catch(() => ({ points: [] })),
  ])
  const articles = arts.results || []
  const todayStr = new Date().toISOString().slice(0, 10)
  const d = (await getNewsDigest().catch(() => null)) || {}
  return {
    platforms: plat,
    sources: col.sources || [],
    globalArticles: articles,
    totalCount: arts.count || 0,
    trends: tr,
    heatHistory: hh,
    newsDigest: { official: d.official || [], tech: d.tech || [] },
    addedToday: articles.filter(a => (a.created_at || '').slice(0, 10) === todayStr).length,
    totalHeat: articles.reduce((s, a) => s + (a.heat_score || 0), 0),
  }
}

onMounted(async () => {
  if (loaded.value) return  // 缓存命中，setup 已填充
  try {
    const data = await fetchHomeData()
    setHomeCache(data)
    applyHomeData(data)
  } catch {
    loaded.value = true
  }
})
</script>

<style scoped>
.homepage {
  max-width: 1600px;
  margin: 0 auto;
}
.home-layout {
  display: flex;
  gap: 24px;
  align-items: flex-start;
  padding: 0 20px;
}
.main-col {
  flex: 1;
  min-width: 0;
}
.side-col {
  flex: 0 0 320px;
}

.home-section {
  margin-bottom: 28px;
}
.section-head {
  margin-bottom: 14px;
}
.section-title {
  font-size: 18px;
  font-weight: 700;
  color: var(--text-primary);
  margin: 0;
}

/* 跨平台最热：列表式缩略图 */
.feed-list {
  border: 1px solid var(--border-color);
  border-radius: var(--radius-card);
  background: var(--bg-card);
  overflow: hidden;
}

/* 今日要闻 */
.news-head {
  display: flex;
  align-items: baseline;
  justify-content: space-between;
}
.section-more {
  font-size: 12px;
  color: var(--color-accent);
  text-decoration: none;
}
.news-blocks {
  display: flex;
  flex-direction: column;
  gap: 18px;
}
.news-sub-title {
  font-size: 13px;
  font-weight: 700;
  color: var(--text-secondary);
  margin: 0 0 8px;
}
.news-list {
  list-style: none;
  padding: 0;
  margin: 0;
  border: 1px solid var(--border-color);
  border-radius: var(--radius-card);
  overflow: hidden;
  background: var(--bg-card);
}
.news-row {
  display: flex;
  align-items: center;
  gap: 10px;
  padding: 10px 16px;
  border-bottom: 1px solid var(--border-color);
  transition: background 0.15s;
  animation: feedIn 0.25s ease;
}
.news-row:last-child {
  border-bottom: none;
}
.news-row:hover {
  background: var(--bg-card-hover);
}
.news-imp {
  flex: none;
  min-width: 22px;
  height: 22px;
  border-radius: 6px;
  display: flex;
  align-items: center;
  justify-content: center;
  font-size: 12px;
  font-weight: 700;
  background: var(--bg-primary);
  color: var(--color-ai);
}
.news-imp.hi {
  background: #fef2f2;
  color: #dc2626;
}
.news-title {
  flex: 1;
  color: var(--text-primary);
  font-size: 14px;
  text-decoration: none;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}
.news-title:hover {
  color: var(--color-accent);
}
.news-src {
  flex: none;
  font-size: 11px;
  color: var(--text-muted);
  background: var(--bg-primary);
  padding: 1px 8px;
  border-radius: 8px;
}
.news-cluster {
  flex: none;
  font-size: 11px;
  color: var(--text-secondary);
}

/* 各平台热榜 */
.platform-grid {
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(300px, 1fr));
  gap: 16px;
}
.platform-card {
  border: 1px solid var(--border-color);
  border-radius: var(--radius-card);
  background: var(--bg-card);
  overflow: hidden;
  transition: box-shadow 0.2s;
  animation: feedIn 0.25s ease;
}
.platform-card:hover {
  box-shadow: var(--shadow-card-hover);
}
.pc-head {
  display: flex;
  align-items: center;
  gap: 8px;
  padding: 12px 14px;
  border-bottom: 1px solid var(--border-color);
  text-decoration: none;
}
.pc-head:hover {
  background: var(--bg-card-hover);
}
.pc-icon {
  font-size: 18px;
}
.pc-name {
  flex: 1;
  font-size: 14px;
  font-weight: 600;
  color: var(--text-primary);
}
.pc-more {
  color: var(--text-muted);
  font-size: 16px;
}
.pc-list {
  list-style: none;
  padding: 0;
  margin: 0;
}
.pc-row {
  display: flex;
  align-items: center;
  gap: 8px;
  padding: 8px 14px;
  cursor: pointer;
  transition: background 0.15s;
}
.pc-row:hover {
  background: var(--bg-card-hover);
}
.pc-rank {
  flex: none;
  width: 16px;
  font-size: 12px;
  font-weight: 700;
  color: var(--text-muted);
  text-align: center;
}
.pc-title {
  flex: 1;
  color: var(--text-primary);
  font-size: 13px;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}
.pc-heat {
  flex: none;
  font-size: 12px;
  color: var(--text-muted);
}
.pc-empty {
  padding: 16px;
  text-align: center;
  font-size: 12px;
  color: var(--text-muted);
}
.empty {
  text-align: center;
  padding: 48px 0;
  color: var(--text-muted);
  font-size: 14px;
  border: 1px dashed var(--border-color);
  border-radius: var(--radius-card);
}

/* 骨架屏（加载占位，尺寸对齐真实内容避免跳变） */
.sk-feed {
  display: flex;
  gap: 12px;
  padding: 12px 14px;
  border-bottom: 1px solid var(--border-color);
}
.sk-thumb {
  flex: none;
  width: 88px;
  height: 64px;
  border-radius: 6px;
}
.sk-feed-body {
  flex: 1;
  min-width: 0;
  display: flex;
  flex-direction: column;
  gap: 8px;
  padding-top: 2px;
}
.sk-line {
  height: 12px;
}
.sk-news {
  display: flex;
  align-items: center;
  gap: 10px;
  padding: 12px 16px;
  border-bottom: 1px solid var(--border-color);
}
.sk-badge {
  flex: none;
  width: 22px;
  height: 22px;
  border-radius: 6px;
}
.sk-src {
  flex: none;
  width: 52px;
  height: 14px;
  border-radius: 8px;
}
.sk-card {
  border: 1px solid var(--border-color);
  border-radius: var(--radius-card);
  overflow: hidden;
  background: var(--bg-card);
  padding: 12px 14px;
  display: flex;
  flex-direction: column;
  gap: 10px;
}
.sk-card-head {
  height: 16px;
  width: 40%;
  margin-bottom: 4px;
}
.sk-card-row {
  height: 12px;
  width: 100%;
}

/* 右栏 Bento 看板 */
.bento {
  display: grid;
  grid-template-columns: 1fr 1fr;
  gap: 10px;
  margin-top: 10px;
}
.bento-big {
  grid-column: 1 / -1;
}
.bento-wide {
  grid-column: 1 / -1;
}

@media (max-width: 900px) {
  .home-layout {
    flex-direction: column;
  }
  .side-col {
    flex: 1 1 auto;
    width: 100%;
  }
}
</style>
