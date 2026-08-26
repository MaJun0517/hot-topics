<template>
  <div class="homepage">
    <!-- 顶部数据概览（分离卡片） -->
    <StatsStrip :stats="stats" />

    <div class="home-layout">
      <!-- 左栏：聚合内容 -->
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
                <li v-for="(a, i) in p.items" :key="a.id" class="pc-row" @click="goArticle(a)">
                  <span class="pc-rank" :class="{ top: i < 3 }">{{ i + 1 }}</span>
                  <span class="pc-title">{{ a.title }}</span>
                  <span class="pc-heat">{{ fmtHeat(a.heat_score) }}</span>
                </li>
              </ol>
              <div v-else class="pc-empty">暂无数据</div>
            </div>
          </div>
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
                  <router-link :to="`/news/${n.id}`" class="news-title">{{ n.title }}</router-link>
                  <span class="news-src">{{ n.source_name }}</span>
                  <span v-if="n.cluster_size > 1" class="news-cluster">{{ n.cluster_size }}篇同题</span>
                </li>
              </ol>
            </div>
          </div>
          <div v-else class="empty">暂无资讯，运行「一键采集」后这里会出现每日要闻</div>
        </section>
      </div>

      <!-- 右栏：AI 分析 -->
      <div class="side-col">
        <AiTrendCard :data="trends" />
      </div>
    </div>
  </div>
</template>

<script setup>
import { ref, computed, onMounted } from 'vue'
import { useRouter } from 'vue-router'
import api from '../api'
import { getPlatforms, getArticles, getNewsDigest, getTrends } from '../api'
import { getHomeCache, setHomeCache } from '../utils/homeCache'
import { usePlatformModal } from '../stores/platformModal'
import StatsStrip from '../components/StatsStrip.vue'
import AiTrendCard from '../components/chat/AiTrendCard.vue'

const router = useRouter()
const platformModal = usePlatformModal()

const platforms = ref([])
const sources = ref([])
const globalArticles = ref([])
const newsDigest = ref({ official: [], tech: [] })
const totalCount = ref(0)
const loaded = ref(false)
const trends = ref(null)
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

// 按平台分组（每个平台取前 8），只显示 hot 分类平台
const platformCards = computed(() => {
  const map = {}
  for (const a of globalArticles.value) {
    const slug = a.platform_slug || a.platform
    if (!map[slug]) map[slug] = []
    if (map[slug].length < 8) map[slug].push(a)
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
function openPlatform(p) {
  platformModal.open(p)
}

function applyHomeData(data) {
  platforms.value = data.platforms
  sources.value = data.sources
  globalArticles.value = data.globalArticles
  totalCount.value = data.totalCount
  trends.value = data.trends
  newsDigest.value = data.newsDigest
  addedToday.value = data.addedToday
  totalHeat.value = data.totalHeat
  loaded.value = true
}

async function fetchHomeData() {
  const [plat, col, tr, countRes] = await Promise.all([
    getPlatforms().catch(() => []),
    api.get('/collection-status/').then(r => r.data).catch(() => ({ sources: [] })),
    getTrends(null).catch(() => null),
    getArticles({ ordering: '-heat_score', page_size: 1 }).catch(() => ({ count: 0 })),
  ])
  // 每平台单独取 Top8，避免被高热度平台霸榜导致其它平台卡稀疏
  const hotPlatforms = (plat || []).filter(p => p.category === 'hot')
  const perPlatform = await Promise.all(
    hotPlatforms.map(p =>
      getArticles({ platform: p.slug, page_size: 8 })
        .then(r => r.results || [])
        .catch(() => [])
    )
  )
  const globalArticles = perPlatform.flat()
  const todayStr = new Date().toISOString().slice(0, 10)
  const d = (await getNewsDigest().catch(() => null)) || {}
  return {
    platforms: plat,
    sources: col.sources || [],
    globalArticles,
    totalCount: countRes.count || 0,
    trends: tr,
    newsDigest: { official: d.official || [], tech: d.tech || [] },
    addedToday: globalArticles.filter(a => (a.created_at || '').slice(0, 10) === todayStr).length,
    totalHeat: globalArticles.reduce((s, a) => s + (a.heat_score || 0), 0),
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
  flex: 0 0 280px;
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
  width: 18px;
  font-size: 12px;
  font-weight: 700;
  color: var(--text-muted);
  text-align: center;
}
.pc-rank.top {
  color: #dc2626;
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
