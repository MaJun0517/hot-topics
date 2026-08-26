<template>
  <div class="homepage">
    <!-- 顶部数据概览条 -->
    <StatsStrip :stats="stats" />

    <div class="home-layout">
      <!-- 左栏：聚合内容 -->
      <div class="main-col">
        <!-- 今日跨平台最热 -->
        <section class="home-section">
          <div class="section-head">
            <h3 class="section-title">🔥 今日跨平台最热</h3>
          </div>
          <ol v-if="hotList.length" class="hot-list">
            <li v-for="(a, i) in hotList" :key="a.id" class="hot-row" @click="goArticle(a)">
              <span class="hot-rank" :class="{ top: i < 3 }">{{ i + 1 }}</span>
              <span class="hot-title">{{ a.title }}</span>
              <span class="hot-tag" :style="tagStyle(a.platform)">{{ platformName(a.platform) }}</span>
              <span class="hot-heat">{{ fmtHeat(a.heat_score) }}</span>
            </li>
          </ol>
          <div v-else class="empty">暂无热点数据，运行「一键采集」抓取</div>
        </section>

        <!-- 今日要闻（官方 + 科技两个区块） -->
        <section class="home-section">
          <div class="section-head news-head">
            <h3 class="section-title">📰 今日要闻</h3>
            <router-link to="/news" class="section-more">全部 ›</router-link>
          </div>
          <div v-if="digestHasItems" class="news-blocks">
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
          <div class="platform-grid">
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

      <!-- 右栏：AI 趋势解读（全平台） -->
      <div class="side-col">
        <TrendSidebar :platform="null" />
      </div>
    </div>
  </div>
</template>

<script setup>
import { ref, computed, onMounted } from 'vue'
import { useRouter } from 'vue-router'
import api from '../api'
import { getPlatforms, getArticles, getNewsDigest } from '../api'
import StatsStrip from '../components/StatsStrip.vue'
import TrendSidebar from '../components/TrendSidebar.vue'

const router = useRouter()

const platforms = ref([])
const sources = ref([])
const globalArticles = ref([])
const newsDigest = ref({ official: [], tech: [] })
const totalCount = ref(0)
const loaded = ref(false)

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
}))

const hotList = computed(() => globalArticles.value.slice(0, 10))

// 按平台分组（每个平台取前 5），未命中平台展示为空卡
// 注意：按 platform_slug 分组（platform 字段是 FK id，不能与 p.slug 对上）
// 只显示 hot 分类平台——news 平台（RSS/兜底）数据在 NewsItem 表，不占热榜网格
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

onMounted(async () => {
  try {
    platforms.value = await getPlatforms()
  } catch { /* 不阻塞 */ }
  try {
    const [col, arts] = await Promise.all([
      api.get('/collection-status/').then(r => r.data).catch(() => ({ sources: [] })),
      getArticles({ ordering: '-heat_score', page_size: 30 }).catch(() => ({ results: [], count: 0 })),
    ])
    sources.value = col.sources || []
    globalArticles.value = arts.results || []
    totalCount.value = arts.count || 0
  } finally {
    loaded.value = true
  }
  try {
    const d = (await getNewsDigest()) || {}
    newsDigest.value = { official: d.official || [], tech: d.tech || [] }
  } catch { /* 要闻为空不阻塞 */ }
})
</script>

<style scoped>
.homepage {
  max-width: 1360px;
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

/* 今日跨平台最热 */
.hot-list {
  list-style: none;
  padding: 0;
  margin: 0;
  border: 1px solid var(--border-color);
  border-radius: var(--radius-card);
  overflow: hidden;
  background: var(--bg-card);
}
.hot-row {
  display: flex;
  align-items: center;
  gap: 12px;
  padding: 12px 16px;
  border-bottom: 1px solid var(--border-color);
  cursor: pointer;
  transition: background 0.15s;
}
.hot-row:last-child {
  border-bottom: none;
}
.hot-row:hover {
  background: var(--bg-card-hover);
}
.hot-rank {
  flex: none;
  width: 24px;
  height: 24px;
  border-radius: 6px;
  display: flex;
  align-items: center;
  justify-content: center;
  font-size: 12px;
  font-weight: 700;
  background: var(--bg-primary);
  color: var(--text-muted);
}
.hot-rank.top {
  background: #fef2f2;
  color: #dc2626;
}
.hot-title {
  flex: 1;
  color: var(--text-primary);
  font-size: 14px;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}
.hot-tag {
  flex: none;
  font-size: 11px;
  padding: 1px 8px;
  border-radius: 8px;
  border: 1px solid;
}
.hot-heat {
  flex: none;
  width: 64px;
  text-align: right;
  font-size: 13px;
  font-weight: 600;
  color: var(--text-secondary);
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
  grid-template-columns: repeat(auto-fill, minmax(280px, 1fr));
  gap: 16px;
}
.platform-card {
  border: 1px solid var(--border-color);
  border-radius: var(--radius-card);
  background: var(--bg-card);
  overflow: hidden;
  transition: box-shadow 0.2s;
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
