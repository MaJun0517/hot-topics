<template>
  <div class="homepage">
    <!-- 顶部数据概览 -->
    <StatsStrip :stats="stats" />

    <div class="home-layout">
      <!-- 左栏：AI 分析 + 选题相似推荐 -->
      <div class="side-col">
        <AiTrendCard :analysis="analysis" :loading="analysisBusy" :last-collected="stats.lastCollected" @refresh="handleRunAnalysis" />
        <section class="home-section topic-card">
          <div class="section-head">
            <h3 class="section-title"><Lightbulb :size="18" class="sec-icon" />选题相似推荐</h3>
          </div>
          <div class="topic-search">
            <input v-model="topicQuery" type="search" placeholder="输入选题方向，找历史相似热点…" @keydown.enter="runTopicSearch" />
            <button :disabled="topicBusy || !topicQuery.trim()" @click="runTopicSearch">{{ topicBusy ? '检索中…' : '找相似' }}</button>
          </div>
          <div v-if="topicError" class="topic-error">{{ topicError }}</div>
          <ol v-else-if="topicResults.length" class="topic-list">
            <li v-for="(it, i) in topicResults" :key="it.id" class="topic-row">
              <span class="topic-rank">{{ i + 1 }}</span>
              <span class="topic-main">
                <a :href="it.url" target="_blank" rel="noopener" class="topic-title" :title="it.title">{{ it.title }}</a>
                <span class="topic-meta">
                  <span>{{ it.kind === 'news' ? '资讯' : '热点' }} · {{ it.platform }}</span>
                  <span v-if="it.heat != null">热度 {{ fmtHeat(it.heat) }}</span>
                  <span class="topic-dist">相似 {{ it.distance != null ? Number(it.distance).toFixed(2) : '—' }}</span>
                </span>
              </span>
            </li>
          </ol>
          <div v-else-if="topicSearched && !topicBusy" class="topic-empty">未找到相似内容</div>
        </section>
      </div>

      <!-- 右栏：聚合内容 -->
      <div class="main-col">
        <!-- 各平台热榜（2×2 大卡，Top8 摘要，点卡片头开弹窗看全量） -->
        <section class="home-section">
          <div class="section-head">
            <h3 class="section-title"><Flame :size="19" class="sec-icon" />各平台热榜</h3>
          </div>
      <div v-if="!loaded" class="platform-grid">
        <div v-for="i in 4" :key="i" class="sk-card">
          <div class="skeleton sk-card-head"></div>
          <div v-for="j in 8" :key="j" class="skeleton sk-card-row"></div>
        </div>
      </div>
      <div v-else class="platform-grid">
        <div v-for="p in platformCards" :key="p.slug" class="platform-card">
          <button class="pc-head" @click="openPlatform(p)">
            <span class="pc-icon" :style="{ color: p.color }">
              <component :is="platformIcon(p.slug)" :size="18" />
            </span>
            <span class="pc-name">{{ p.name }}</span>
            <span class="pc-more">›</span>
          </button>
          <ol v-if="p.items.length" class="pc-list">
            <li v-for="(a, i) in p.items" :key="a.id" class="pc-row" :class="{ pin: a.is_pinned }" @click.stop="goArticle(a)">
              <span v-if="!a.is_pinned" class="pc-rank" :class="{ top: displayRank(p.items, a, i) <= 3 }">{{ displayRank(p.items, a, i) }}</span>
              <span v-if="a.is_pinned" class="pc-pin">置顶</span>
              <span class="pc-title">{{ a.title }}</span>
              <span class="pc-heat">{{ a.is_pinned ? '—' : fmtHeat(a.heat_score) }}</span>
            </li>
          </ol>
          <div v-else class="pc-empty">暂无数据</div>
        </div>
      </div>
    </section>

    <!-- 新闻资讯（按来源分卡片，点卡片头开弹窗，条目单击进详情页） -->
    <section class="home-section">
      <div class="section-head">
        <h3 class="section-title"><Newspaper :size="18" class="sec-icon" />新闻资讯</h3>
      </div>
      <div v-if="!loaded" class="news-grid">
        <div v-for="i in 4" :key="i" class="sk-card">
          <div class="skeleton sk-card-head"></div>
          <div v-for="j in 5" :key="j" class="skeleton sk-card-row"></div>
        </div>
      </div>
      <div v-else class="news-grid">
        <div v-for="s in displayNewsCards" :key="s.source_name" class="news-card" @click="openNewsSource(s)">
          <button class="nc-head">
            <span class="nc-icon"><Newspaper :size="16" /></span>
            <span class="nc-name">{{ s.source_name }}</span>
            <span class="nc-more">›</span>
          </button>
          <ol v-if="s.items.length" class="nc-list">
            <li v-for="(n, i) in s.items" :key="n.id" class="nc-row" @click.stop="goNewsDetail(n)">
              <span class="nc-rank" :class="{ top: i < 3 }">{{ i + 1 }}</span>
              <span class="nc-title">{{ n.title }}</span>
              <span class="nc-time">{{ timeAgo(n.published_at) }}</span>
            </li>
          </ol>
          <div v-else class="nc-empty">暂无数据</div>
        </div>
      </div>
        </section>
      </div>
    </div>
  </div>
</template>

<script setup>
import { ref, computed, onMounted, watch } from 'vue'
import { useRouter } from 'vue-router'
import { Flame, Lightbulb, Newspaper } from 'lucide-vue-next'
import api from '../api'
import { getPlatforms, getArticles, getNewsSources, getNews, getAiAnalysis, runAiAnalysis, semanticSearch } from '../api'
import { getHomeCache, setHomeCache } from '../utils/homeCache'
import { refreshTick } from '../utils/refreshBus'
import { platformIcon } from '../utils/platformIcons'
import { usePlatformModal } from '../stores/platformModal'
import { useNewsModal } from '../stores/newsModal'
import StatsStrip from '../components/StatsStrip.vue'
import AiTrendCard from '../components/chat/AiTrendCard.vue'

const router = useRouter()
const platformModal = usePlatformModal()
const newsModal = useNewsModal()

const platforms = ref([])
const sources = ref([])
const globalArticles = ref([])
const newsCards = ref([])
const totalCount = ref(0)
const loaded = ref(false)
const analysis = ref(null)
const analysisBusy = ref(false)
const addedToday = ref(0)
const peakHeat = ref(0)

// 选题相似推荐（语义检索）
const topicQuery = ref('')
const topicResults = ref([])
const topicBusy = ref(false)
const topicError = ref('')
const topicSearched = ref(false)

async function runTopicSearch() {
  const q = topicQuery.value.trim()
  if (!q || topicBusy.value) return
  topicBusy.value = true
  topicError.value = ''
  topicSearched.value = true
  try {
    const r = await semanticSearch(q, 5, 'all')
    if (!r.available) { topicError.value = r.error || '语义检索未启用'; topicResults.value = []; return }
    if (r.error) { topicError.value = r.error; topicResults.value = []; return }
    topicResults.value = r.items || []
  } catch (e) {
    topicError.value = '检索失败：' + (e.message || e)
    topicResults.value = []
  } finally {
    topicBusy.value = false
  }
}

// 缓存命中：setup 期同步初始化，首帧即内容（不闪骨架/空态）
const cached = getHomeCache()
if (cached) {
  platforms.value = cached.platforms
  sources.value = cached.sources
  globalArticles.value = cached.globalArticles
  totalCount.value = cached.totalCount
  analysis.value = cached.analysis || null
  newsCards.value = cached.newsCards || []
  addedToday.value = cached.addedToday
  peakHeat.value = cached.peakHeat || 0
  loaded.value = true
}

const stats = computed(() => {
  const collected = lastCollectedInfo()
  return {
    total: totalCount.value,
    platformCount: platforms.value.length,
    lastCollected: collected.text,
    lastCollectedMinutes: collected.minutes,
    healthy: sources.value.filter(s => !s.last_result?.error).length,
    failing: sources.value.filter(s => !!s.last_result?.error).length,
    peakHeat: peakHeat.value,
    addedToday: addedToday.value,
  }
})

// 按平台分组，每组只展示 Top8（全量在弹窗）
const platformCards = computed(() => {
  const map = {}
  for (const a of globalArticles.value) {
    const slug = a.platform_slug || a.platform
    if (!map[slug]) map[slug] = []
    if (map[slug].length < 100) map[slug].push(a)
  }
  return platforms.value
    .filter(p => p.category === 'hot')
    .map(p => ({ ...p, items: (map[p.slug] || []).slice(0, 8) }))
})

// 新闻卡片同样只展示 Top8（防御：旧缓存可能带超量条目）
const displayNewsCards = computed(() =>
  newsCards.value.map(s => ({ ...s, items: s.items.slice(0, 8) }))
)

function fmtHeat(h) {
  if (h == null) return '—'
  if (h >= 10000) return (h / 10000).toFixed(1) + '万'
  return String(h)
}
// 置顶项不计名次：非置顶条目按热度从 1 开始编号
function displayRank(list, a, i) {
  if (a.is_pinned) return ''
  let r = 1
  for (let j = 0; j < i; j++) if (!(list[j] && list[j].is_pinned)) r++
  return r
}
function lastCollectedInfo() {
  let max = null
  for (const s of sources.value) {
    if (s.last_collected_at && (!max || s.last_collected_at > max)) max = s.last_collected_at
  }
  if (!max) return { minutes: null, text: '从未' }
  const diff = Date.now() - new Date(max).getTime()
  const min = Math.floor(diff / 60000)
  let text
  if (min < 1) text = '刚刚'
  else if (min < 60) text = `${min} 分钟前`
  else if (min < 1440) text = `${Math.floor(min / 60)} 小时前`
  else text = `${Math.floor(min / 1440)} 天前`
  return { minutes: min, text }
}
function goArticle(a) {
  // 无详情页：直接打开原文链接
  if (a.source_url) window.open(a.source_url, '_blank', 'noopener')
}
function openPlatform(p) {
  platformModal.open(p)
}
function openNewsSource(s) {
  newsModal.open(s)
}
function goNewsDetail(n) {
  router.push(`/news/${n.id}`)
}
function timeAgo(ts) {
  if (!ts) return ''
  const diff = Date.now() - new Date(ts).getTime()
  const min = Math.floor(diff / 60000)
  if (min < 1) return '刚刚'
  if (min < 60) return `${min} 分钟前`
  const hr = Math.floor(min / 60)
  if (hr < 24) return `${hr} 小时前`
  return `${Math.floor(hr / 24)} 天前`
}
async function fetchNewsCardsData() {
  const srcs = (await getNewsSources().catch(() => [])) || []
  return Promise.all(srcs.map(async s => ({
    ...s,
    items: (await getNews({ source: s.source_name, page_size: 8, ordering: '-published_at' })
      .catch(() => ({ results: [] }))).results || [],
  })))
}

function applyHomeData(data) {
  platforms.value = data.platforms
  sources.value = data.sources
  globalArticles.value = data.globalArticles
  totalCount.value = data.totalCount
  analysis.value = data.analysis
  newsCards.value = data.newsCards || []
  addedToday.value = data.addedToday
  peakHeat.value = data.peakHeat || 0
  loaded.value = true
}

async function fetchHomeData() {
  const [plat, col, aiAnalysis, countRes] = await Promise.all([
    getPlatforms().catch(() => []),
    api.get('/collection-status/').then(r => r.data).catch(() => ({ sources: [] })),
    getAiAnalysis().catch(() => null),
    getArticles({ ordering: '-heat_score', page_size: 1 }).catch(() => ({ count: 0, results: [] })),
  ])
  // 每平台单独取 Top100（统计「今日新增」需要全量），卡片展示仍只截 Top8
  const hotPlatforms = (plat || []).filter(p => p.category === 'hot')
  const perPlatform = await Promise.all(
    hotPlatforms.map(p =>
      getArticles({ platform: p.slug, page_size: 100 })
        .then(r => r.results || [])
        .catch(() => [])
    )
  )
  const globalArticles = perPlatform.flat()
  const todayStr = new Date().toISOString().slice(0, 10)
  const newsCards = await fetchNewsCardsData()
  return {
    platforms: plat,
    sources: col.sources || [],
    globalArticles,
    totalCount: countRes.count || 0,
    analysis: aiAnalysis,
    newsCards,
    addedToday: globalArticles.filter(a => (a.created_at || '').slice(0, 10) === todayStr).length,
    peakHeat: countRes.results?.[0]?.heat_score || 0,
  }
}

async function handleRunAnalysis() {
  if (analysisBusy.value) return
  analysisBusy.value = true
  try {
    const r = await runAiAnalysis()
    analysis.value = r
    setHomeCache({ ...getHomeCache(), analysis: r })
  } finally {
    analysisBusy.value = false
  }
}

// 一键采集完成后刷新（保留旧内容后台更新，不整页 reload）
watch(refreshTick, async () => {
  try {
    const data = await fetchHomeData()
    setHomeCache(data)
    applyHomeData(data)
  } catch { /* 刷新失败保留旧数据 */ }
})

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
  width: 100%;
}

.home-layout {
  display: flex;
  gap: 24px;
  align-items: stretch;   /* 两栏等高：右栏随左栏 AI 高度伸展，底部不留白 */
}
.main-col {
  flex: 1;
  min-width: 0;
  display: flex;
  flex-direction: column;
}
.side-col {
  flex: 0 0 300px;
  align-self: flex-start; /* AI 内容短时保持自然高度，不拉出空白卡片 */
}

.home-section {
  margin-bottom: 28px;
  display: flex;
  flex-direction: column;
  flex: 1 1 auto;
  min-height: 0;
}
.section-head {
  margin-bottom: 14px;
  flex: none;
}
.section-title {
  display: flex;
  align-items: center;
  gap: 8px;
  font-size: 20px;
  font-weight: 700;
  color: var(--text-primary);
  margin: 0;
}
.sec-icon {
  color: var(--color-heat);
}

/* 新闻资讯（按来源分卡片，点卡片头开弹窗，条目进详情页） */
.news-grid {
  display: grid;
  grid-template-columns: repeat(2, 1fr);
  grid-auto-rows: 1fr;
  gap: 16px;
  flex: 1;
  min-height: 0;
}
.news-card {
  border: 1px solid var(--border-color);
  border-radius: var(--radius-card);
  background: var(--bg-card);
  overflow: hidden;
  cursor: pointer;
  transition: box-shadow 0.2s;
  animation: feedIn 0.25s ease;
  display: flex;
  flex-direction: column;
  min-height: 0;
}
.news-card:hover {
  box-shadow: var(--shadow-card-hover);
}
.nc-head {
  display: flex;
  align-items: center;
  gap: 8px;
  width: 100%;
  padding: 12px 14px;
  border-bottom: 1px solid var(--border-color);
  text-align: left;
}
.nc-head:hover {
  background: var(--bg-card-hover);
}
.nc-icon {
  display: inline-flex;
  color: var(--text-secondary);
}
.nc-name {
  flex: 1;
  font-size: 15px;
  font-weight: 600;
  color: var(--text-primary);
}
.nc-more {
  color: var(--text-muted);
  font-size: 16px;
}
.nc-list {
  list-style: none;
  padding: 0;
  margin: 0;
  flex: 1;
  min-height: 0;
  display: flex;
  flex-direction: column;
  justify-content: space-between; /* 行均匀分布填满卡片高度，底部不留白 */
}
.nc-row {
  display: flex;
  align-items: center;
  gap: 8px;
  padding: 8px 14px;
  cursor: pointer;
  transition: background 0.15s;
}
.nc-row:hover {
  background: var(--bg-card-hover);
}
.nc-rank {
  flex: none;
  width: 18px;
  font-size: 13px;
  font-weight: 700;
  color: var(--text-muted);
  text-align: center;
  font-variant-numeric: tabular-nums;
}
.nc-rank.top {
  color: #dc2626;
}
.nc-title {
  flex: 1;
  color: var(--text-primary);
  font-size: 14px;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}
.nc-row:hover .nc-title {
  color: var(--color-accent);
}
.nc-time {
  flex: none;
  font-size: 12px;
  color: var(--text-muted);
}
.nc-empty {
  flex: 1;
  display: flex;
  align-items: center;
  justify-content: center;
  font-size: 12px;
  color: var(--text-muted);
}

/* 各平台热榜（主内容 2×2 大卡，Top8 摘要） */
.platform-grid {
  display: grid;
  grid-template-columns: repeat(2, 1fr);
  grid-auto-rows: 1fr;
  gap: 16px;
  flex: 1;
  min-height: 0;
}
.platform-card {
  border: 1px solid var(--border-color);
  border-radius: var(--radius-card);
  background: var(--bg-card);
  overflow: hidden;
  transition: box-shadow 0.2s;
  animation: feedIn 0.25s ease;
  display: flex;
  flex-direction: column;
  min-height: 0;
}
.platform-card:hover {
  box-shadow: var(--shadow-card-hover);
}
.pc-head {
  display: flex;
  align-items: center;
  gap: 8px;
  width: 100%;
  padding: 12px 14px;
  border-bottom: 1px solid var(--border-color);
  text-align: left;
}
.pc-head:hover {
  background: var(--bg-card-hover);
}
.pc-icon {
  display: inline-flex;
  flex: none;
}
.pc-name {
  flex: 1;
  font-size: 15px;
  font-weight: 600;
  color: var(--text-primary);
}
.pc-more {
  color: var(--text-muted);
  font-size: 17px;
}
.pc-list {
  list-style: none;
  padding: 0;
  margin: 0;
  flex: 1;
  min-height: 0;
  display: flex;
  flex-direction: column;
  justify-content: space-between; /* 行均匀分布填满卡片高度，底部不留白 */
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
  width: 18px;
  font-size: 13px;
  font-weight: 700;
  color: var(--text-muted);
  text-align: center;
  font-variant-numeric: tabular-nums;
}
.pc-rank.top {
  color: #dc2626;
}
.pc-pin {
  flex: none;
  font-size: 11px;
  font-weight: 700;
  color: #fff;
  background: #f59e0b;
  border-radius: 4px;
  padding: 1px 5px;
}
.pc-row.pin .pc-title {
  font-size: 15px;
  font-weight: 600;
}
.pc-title {
  flex: 1;
  color: var(--text-primary);
  font-size: 14px;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}
.pc-row:hover .pc-title {
  color: var(--color-accent);
}
.pc-heat {
  flex: none;
  font-size: 13px;
  color: var(--text-muted);
  font-variant-numeric: tabular-nums;
}
.pc-empty {
  flex: 1;
  display: flex;
  align-items: center;
  justify-content: center;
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
.topic-card {
  margin-top: 14px;
}
.topic-search {
  display: flex;
  gap: 8px;
}
.topic-search input {
  flex: 1;
  min-width: 0;
  height: 34px;
  padding: 0 10px;
  border-radius: 10px;
  border: 1px solid var(--border-node);
  background: var(--bg-card);
  color: var(--text-primary);
  font-size: 12.5px;
  font-family: inherit;
  outline: none;
}
.topic-search input:focus {
  border-color: var(--color-accent);
  box-shadow: 0 0 0 3px rgba(79, 124, 255, 0.15);
}
.topic-search button {
  flex: none;
  height: 34px;
  padding: 0 14px;
  border-radius: 10px;
  border: none;
  background: var(--color-accent);
  color: #fff;
  font-size: 12.5px;
  cursor: pointer;
  font-family: inherit;
}
.topic-search button:disabled {
  opacity: 0.5;
  cursor: not-allowed;
}
.topic-error {
  margin-top: 8px;
  font-size: 12px;
  color: var(--color-error);
  background: var(--color-error-bg);
  border-radius: 6px;
  padding: 6px 10px;
}
.topic-list {
  margin: 8px 0 0;
  padding: 0;
  list-style: none;
}
.topic-row {
  display: flex;
  gap: 8px;
  padding: 6px 0;
  border-bottom: 1px solid var(--border-color);
  align-items: baseline;
}
.topic-row:last-child {
  border-bottom: none;
}
.topic-rank {
  flex: none;
  width: 18px;
  text-align: right;
  color: var(--text-muted);
  font-size: 11px;
  font-variant-numeric: tabular-nums;
}
.topic-main {
  flex: 1;
  min-width: 0;
  display: flex;
  flex-direction: column;
  gap: 2px;
}
.topic-title {
  color: var(--text-primary);
  font-size: 12.5px;
  text-decoration: none;
  word-break: break-all;
  line-height: 1.5;
}
.topic-title:hover {
  color: var(--color-accent);
}
.topic-meta {
  display: flex;
  gap: 8px;
  font-size: 11px;
  color: var(--text-muted);
}
.topic-dist {
  color: var(--color-accent);
  font-variant-numeric: tabular-nums;
}
.topic-empty {
  margin-top: 8px;
  font-size: 12px;
  color: var(--text-muted);
}
</style>
