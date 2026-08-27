<template>
  <div class="homepage">
    <!-- 顶部数据概览（分离卡片） -->
    <StatsStrip :stats="stats" />

    <div class="home-layout">
      <!-- 左栏：AI 分析 -->
      <div class="side-col">
        <AiTrendCard :analysis="analysis" :loading="analysisBusy" @refresh="handleRunAnalysis" />
      </div>

      <!-- 右栏：聚合内容 -->
      <div class="main-col">
        <!-- 各平台热榜（主内容，2×2 大卡） -->
        <section class="home-section">
          <div class="section-head">
            <h3 class="section-title">🔥 各平台热榜</h3>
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
                <span class="pc-icon">{{ p.icon }}</span>
                <span class="pc-name">{{ p.name }}</span>
                <span class="pc-more">›</span>
              </button>
              <ol v-if="p.items.length" class="pc-list">
                <li v-for="(a, i) in p.items" :key="a.id" class="pc-row" :class="{ pin: a.is_pinned }" @click.stop @dblclick.stop="goArticle(a)">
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

        <!-- 新闻资讯（按来源分卡片，点卡片开弹窗，条目进详情页） -->
        <section class="home-section">
          <div class="section-head">
            <h3 class="section-title">📰 新闻资讯</h3>
          </div>
          <div v-if="!loaded" class="news-grid">
            <div v-for="i in 4" :key="i" class="sk-card">
              <div class="skeleton sk-card-head"></div>
              <div v-for="j in 5" :key="j" class="skeleton sk-card-row"></div>
            </div>
          </div>
          <div v-else class="news-grid">
            <div v-for="s in newsCards" :key="s.source_name" class="news-card" @click="openNewsSource(s)">
              <button class="nc-head">
                <span class="nc-icon">📰</span>
                <span class="nc-name">{{ s.source_name }}</span>
                <span class="nc-more">›</span>
              </button>
              <ol v-if="s.items.length" class="nc-list">
                <li v-for="(n, i) in s.items" :key="n.id" class="nc-row" @click.stop @dblclick.stop="goNewsDetail(n)">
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

    <!-- 悬浮提示：跟随鼠标（双击打开） -->
    <div ref="tipEl" class="dbl-tip" v-show="tipVisible">双击打开</div>
  </div>
</template>

<script setup>
import { ref, computed, onMounted, onUnmounted } from 'vue'
import { useRouter } from 'vue-router'
import api from '../api'
import { getPlatforms, getArticles, getNewsSources, getNews, getAiAnalysis, runAiAnalysis } from '../api'
import { getHomeCache, setHomeCache } from '../utils/homeCache'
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
const totalHeat = ref(0)
// 悬浮提示（跟随鼠标）：延迟出现、短暂显示后自动消失，不抢眼
const tipEl = ref(null)
const tipVisible = ref(false)
let tipEnterTimer = null
let tipHideTimer = null
function onMouseMove(e) {
  const inRow = !!e.target.closest('.pc-row, .nc-row')
  if (inRow) {
    // 实时跟随鼠标（直接改 DOM，不触发组件渲染）
    if (tipEl.value) {
      tipEl.value.style.left = (e.clientX + 12) + 'px'
      tipEl.value.style.top = (e.clientY + 14) + 'px'
    }
    if (!tipEnterTimer) {
      tipEnterTimer = setTimeout(() => {
        tipVisible.value = true
        clearTimeout(tipHideTimer)
        tipHideTimer = setTimeout(() => { tipVisible.value = false }, 2000)
      }, 500)
    }
  } else {
    clearTimeout(tipEnterTimer); tipEnterTimer = null
    clearTimeout(tipHideTimer); tipHideTimer = null
    tipVisible.value = false
  }
}
onMounted(() => document.addEventListener('mousemove', onMouseMove))
onUnmounted(() => document.removeEventListener('mousemove', onMouseMove))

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
  totalHeat.value = cached.totalHeat
  loaded.value = true
}

const stats = computed(() => ({
  total: totalCount.value,
  platformCount: platforms.value.length,
  lastCollected: lastCollectedText(),
  healthy: sources.value.filter(s => !s.last_result?.error).length,
  failing: sources.value.filter(s => !!s.last_result?.error).length,
  totalHeat: totalHeat.value,
  addedToday: addedToday.value,
}))

// 按平台分组（每个平台取前 8），只显示 hot 分类平台
const platformCards = computed(() => {
  const map = {}
  for (const a of globalArticles.value) {
    const slug = a.platform_slug || a.platform
    if (!map[slug]) map[slug] = []
    if (map[slug].length < 100) map[slug].push(a)
  }
  return platforms.value
    .filter(p => p.category === 'hot')
    .map(p => ({ ...p, items: map[p.slug] || [] }))
})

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
    items: (await getNews({ source: s.source_name, page_size: 100, ordering: '-published_at' })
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
  totalHeat.value = data.totalHeat
  loaded.value = true
}

async function fetchHomeData() {
  const [plat, col, aiAnalysis, countRes] = await Promise.all([
    getPlatforms().catch(() => []),
    api.get('/collection-status/').then(r => r.data).catch(() => ({ sources: [] })),
    getAiAnalysis().catch(() => null),
    getArticles({ ordering: '-heat_score', page_size: 1 }).catch(() => ({ count: 0 })),
  ])
  // 每平台单独取 Top8，避免被高热度平台霸榜导致其它平台卡稀疏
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
    totalHeat: globalArticles.reduce((s, a) => s + (a.heat_score || 0), 0),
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
  align-items: flex-start;
  padding: 0 20px;
}
.main-col {
  flex: 1;
  min-width: 0;
}
.side-col {
  flex: 0 0 255px;
}

.home-section {
  margin-bottom: 28px;
}
.section-head {
  margin-bottom: 14px;
}
.section-title {
  font-size: 20px;
  font-weight: 700;
  color: var(--text-primary);
  margin: 0;
}

/* 新闻资讯（按来源分卡片，点卡片开弹窗，条目进详情页） */
.news-grid {
  display: grid;
  grid-template-columns: repeat(2, 1fr);
  gap: 16px;
}
.news-card {
  border: 1px solid var(--border-color);
  border-radius: var(--radius-card);
  background: var(--bg-card);
  overflow: hidden;
  cursor: pointer;
  transition: box-shadow 0.2s;
  animation: feedIn 0.25s ease;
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
  font-size: 16px;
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
  /* 单个新闻卡片内部滚动：固定可视高度，超出滚动 */
  max-height: 220px;
  overflow-y: auto;
}
.nc-list::-webkit-scrollbar {
  width: 6px;
}
.nc-list::-webkit-scrollbar-track {
  background: transparent;
}
.nc-list::-webkit-scrollbar-thumb {
  background: var(--border-color);
  border-radius: 3px;
}
.nc-list::-webkit-scrollbar-thumb:hover {
  background: var(--text-muted);
}
.nc-row {
  display: flex;
  align-items: center;
  gap: 8px;
  padding: 6px 14px;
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
  padding: 16px;
  text-align: center;
  font-size: 12px;
  color: var(--text-muted);
}
@media (max-width: 560px) {
  .news-grid {
    grid-template-columns: 1fr;
  }
}

/* 各平台热榜（主内容 2×2 大卡） */
.platform-grid {
  display: grid;
  grid-template-columns: repeat(2, 1fr);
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
  width: 100%;
  padding: 12px 14px;
  border-bottom: 1px solid var(--border-color);
  text-align: left;
}
.pc-head:hover {
  background: var(--bg-card-hover);
}
.pc-icon {
  font-size: 18px;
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
  /* 单个卡片内部滚动：固定可视高度，超出滚动 */
  max-height: 220px;
  overflow-y: auto;
}
.pc-list::-webkit-scrollbar {
  width: 6px;
}
.pc-list::-webkit-scrollbar-track {
  background: transparent;
}
.pc-list::-webkit-scrollbar-thumb {
  background: var(--border-color);
  border-radius: 3px;
}
.pc-list::-webkit-scrollbar-thumb:hover {
  background: var(--text-muted);
}
.pc-row {
  display: flex;
  align-items: center;
  gap: 8px;
  padding: 6px 14px;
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
.pc-heat {
  flex: none;
  font-size: 13px;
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
/* 悬浮提示：跟随鼠标，无背景仅文字，短暂出现 */
.dbl-tip {
  position: fixed;
  z-index: 999;
  pointer-events: none;
  color: var(--text-muted);
  font-size: 11px;
  white-space: nowrap;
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

@media (max-width: 900px) {
  .home-layout {
    flex-direction: column;
  }
  .side-col {
    flex: 1 1 auto;
    width: 100%;
  }
  .platform-grid {
    grid-template-columns: 1fr;
  }
}
</style>
