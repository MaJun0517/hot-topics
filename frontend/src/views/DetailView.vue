<template>
  <div class="detail-layout">
    <div v-if="loading" class="loading">加载中...</div>

    <template v-else-if="article">
      <!-- 左主栏：阅读 -->
      <div class="detail-main">
        <router-link to="/" class="back-link">← 返回资讯总览</router-link>

        <div class="detail-header">
          <span class="platform-badge" :style="{ background: article.platform_color }">
            {{ article.platform_icon }} {{ article.platform_name }}
          </span>
          <span class="heat">🔥 {{ fmtHeat(article.heat_score) }}</span>
        </div>

        <h1 class="detail-title">{{ article.title }}</h1>

        <div class="detail-meta">
          {{ fmtTime(article.published_at) }} · {{ article.platform_name }} ·
          <span v-if="listedFor">{{ listedFor }}上榜</span>
        </div>

        <div class="detail-summary">{{ article.summary }}</div>

        <div v-if="trajectory.length >= 2" class="trajectory-block">
          <div class="trajectory-head">
            <span>📈 热度轨迹</span>
            <span class="trajectory-trend" :class="trendClass">{{ trendText }}</span>
          </div>
          <LineChart :data="trajectoryData" height="140px" />
        </div>

        <div class="detail-actions">
          <a v-if="article.source_url" :href="article.source_url" target="_blank" rel="noopener" class="btn-primary">查看原文 →</a>
          <button class="btn-ghost" @click="copyTitle">{{ copied ? '已复制 ✓' : '复制标题' }}</button>
        </div>
      </div>

      <!-- 右栏：AI 解读 + 关联 -->
      <div class="detail-side">
        <div v-if="hasAiAnalysis" class="ai-card">
          <div class="ai-card-head">🤖 AI 解读</div>
          <div v-if="article.ai_keywords?.length" class="kw-row">
            <span v-for="kw in article.ai_keywords" :key="kw" class="kw-tag">{{ kw }}</span>
          </div>
          <span v-if="article.ai_sentiment" class="sentiment-badge" :class="'sentiment-' + article.ai_sentiment">
            {{ sentimentLabel(article.ai_sentiment) }}
          </span>
          <p v-if="article.ai_summary" class="ai-text">{{ article.ai_summary }}</p>
        </div>

        <div v-if="platformTop.length" class="side-card">
          <div class="side-card-head">💬 {{ article.platform_name }} 热榜</div>
          <ol class="side-list">
            <li v-for="(a, i) in platformTop" :key="a.id" class="side-row" @click="goArticle(a)">
              <span class="rank" :class="{ cur: a.id === article.id }">{{ i + 1 }}</span>
              <span class="title">{{ a.title }}</span>
              <span class="h">{{ fmtHeat(a.heat_score) }}</span>
            </li>
          </ol>
        </div>

        <div v-if="related.length" class="side-card">
          <div class="side-card-head">🔗 相关热点</div>
          <ol class="side-list">
            <li v-for="a in related" :key="a.id" class="side-row" @click="goArticle(a)">
              <span class="dot">·</span>
              <span class="title">{{ a.title }}</span>
            </li>
          </ol>
        </div>
      </div>
    </template>

    <div v-else class="not-found">文章不存在</div>
  </div>
</template>

<script setup>
import { ref, computed, onMounted } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { getArticle, getRelated, getArticles } from '../api'
import LineChart from '../components/charts/LineChart.vue'

const route = useRoute()
const router = useRouter()
const article = ref(null)
const related = ref([])
const platformTop = ref([])
const loading = ref(true)
const copied = ref(false)

const hasAiAnalysis = computed(() =>
  article.value?.ai_keywords?.length ||
  article.value?.ai_sentiment ||
  article.value?.ai_summary
)
const trajectory = computed(() => article.value?.heat_trajectory || [])
const trajectoryData = computed(() =>
  trajectory.value.map(p => ({ date: (p.captured_at || '').slice(0, 10).slice(5), value: p.heat }))
)
const listedFor = computed(() => {
  const f = article.value?.first_seen_at
  if (!f) return ''
  const mins = Math.floor((Date.now() - new Date(f).getTime()) / 60000)
  if (mins < 60) return `${mins} 分钟`
  if (mins < 1440) return `${Math.floor(mins / 60)} 小时`
  return `${Math.floor(mins / 1440)} 天`
})

const trendClass = computed(() => {
  const t = trajectory.value
  if (t.length < 2) return 'flat'
  const first = t[0].heat
  const last = t[t.length - 1].heat
  if (last > first * 1.05) return 'up'
  if (last < first * 0.95) return 'down'
  return 'flat'
})
const trendText = computed(() => ({ up: '▲ 上升', down: '▼ 下降', flat: '— 平稳' })[trendClass.value])

function fmtHeat(h) {
  if (h == null) return '—'
  return h >= 10000 ? (h / 10000).toFixed(1) + '万' : String(h)
}
function fmtTime(s) {
  const d = new Date(s)
  const p = n => String(n).padStart(2, '0')
  return `${d.getFullYear()}-${p(d.getMonth() + 1)}-${p(d.getDate())} ${p(d.getHours())}:${p(d.getMinutes())}`
}
function sentimentLabel(s) {
  return ({ positive: '😊 正面', negative: '😟 负面', neutral: '😐 中性' })[s] || s
}
async function copyTitle() {
  try {
    await navigator.clipboard.writeText(article.value?.title || '')
    copied.value = true
    setTimeout(() => (copied.value = false), 1500)
  } catch { /* 忽略剪贴板权限失败 */ }
}
function goArticle(a) {
  router.push(`/article/${a.id}`)
}

onMounted(async () => {
  try {
    const id = route.params.id
    const [art, rel] = await Promise.all([
      getArticle(id),
      getRelated(id).catch(() => ({ results: [] })),
    ])
    article.value = art
    related.value = (rel.results || []).slice(0, 6)
    if (art.platform_slug) {
      const top = await getArticles({ platform: art.platform_slug, ordering: '-heat_score', page_size: 5 })
        .catch(() => ({ results: [] }))
      platformTop.value = top.results || []
    }
  } catch {
    article.value = null
  } finally {
    loading.value = false
  }
})
</script>

<style scoped>
.detail-layout {
  display: flex;
  gap: 24px;
  align-items: flex-start;
  max-width: 1120px;
  margin: 0 auto;
}
.detail-main {
  flex: 1;
  min-width: 0;
  max-width: 760px;
}
.detail-side {
  flex: 0 0 300px;
}
.back-link {
  display: inline-block;
  margin-bottom: 16px;
  font-size: 13px;
  color: var(--text-secondary);
}
.back-link:hover {
  color: var(--text-primary);
}
.detail-header {
  display: flex;
  align-items: center;
  gap: 12px;
  margin-bottom: 14px;
}
.platform-badge {
  color: #fff;
  font-size: 12px;
  padding: 3px 10px;
  border-radius: 10px;
}
.heat {
  color: var(--color-heat);
  font-size: 14px;
  font-weight: 700;
}
.detail-title {
  font-size: 24px;
  font-weight: 700;
  line-height: 1.4;
  color: var(--text-primary);
  margin-bottom: 10px;
}
.detail-meta {
  font-size: 12px;
  color: var(--text-muted);
  padding-bottom: 14px;
  border-bottom: 1px solid var(--border-color);
  margin-bottom: 18px;
}
.detail-summary {
  font-size: 15px;
  line-height: 2;
  color: var(--text-primary);
  margin-bottom: 22px;
}
.trajectory-block {
  border: 1px solid var(--border-color);
  border-radius: 10px;
  padding: 12px 14px;
  margin-bottom: 18px;
}
.trajectory-head {
  display: flex;
  align-items: center;
  gap: 8px;
  font-size: 13px;
  font-weight: 700;
  color: var(--text-primary);
  margin-bottom: 8px;
}
.trajectory-trend {
  font-size: 11px;
  font-weight: 600;
  padding: 1px 8px;
  border-radius: 8px;
}
.trajectory-trend.up {
  background: #fef2f2;
  color: #dc2626;
}
.trajectory-trend.down {
  background: #eff6ff;
  color: #2563eb;
}
.trajectory-trend.flat {
  background: var(--bg-primary);
  color: var(--text-muted);
}
.detail-actions {
  display: flex;
  gap: 8px;
}
.btn-primary {
  padding: 8px 18px;
  border-radius: 8px;
  background: #1e40af;
  color: #fff;
  font-size: 13px;
}
.btn-primary:hover {
  background: var(--color-accent-strong);
}
.btn-ghost {
  padding: 8px 18px;
  border-radius: 8px;
  border: 1px solid var(--border-color);
  color: var(--text-secondary);
  font-size: 13px;
}
.btn-ghost:hover {
  background: var(--bg-card-hover);
}

.ai-card {
  background: #f5f3ff;
  border: 1px solid #ede9fe;
  border-radius: 10px;
  padding: 14px;
  margin-bottom: 12px;
}
.ai-card-head {
  font-size: 13px;
  font-weight: 700;
  color: var(--text-primary);
  margin-bottom: 8px;
}
.kw-row {
  display: flex;
  flex-wrap: wrap;
  gap: 4px;
  margin-bottom: 8px;
}
.kw-tag {
  font-size: 10px;
  padding: 1px 8px;
  border-radius: 10px;
  background: #fff;
  border: 1px solid #ede9fe;
  color: #6d28d9;
}
.sentiment-badge {
  display: inline-block;
  font-size: 12px;
  padding: 2px 10px;
  border-radius: 10px;
  font-weight: 600;
  margin-bottom: 8px;
}
.sentiment-positive {
  background: #e8f5e9;
  color: #2e7d32;
}
.sentiment-negative {
  background: #fce4ec;
  color: #c62828;
}
.sentiment-neutral {
  background: #f5f5f5;
  color: #616161;
}
.ai-text {
  font-size: 12.5px;
  line-height: 1.7;
  color: var(--text-secondary);
}

.side-card {
  background: var(--bg-card);
  border: 1px solid var(--border-color);
  border-radius: 10px;
  padding: 12px;
  margin-bottom: 12px;
}
.side-card-head {
  font-size: 13px;
  font-weight: 700;
  color: var(--text-primary);
  margin-bottom: 8px;
}
.side-list {
  list-style: none;
  padding: 0;
  margin: 0;
}
.side-row {
  display: flex;
  align-items: center;
  gap: 6px;
  padding: 5px 0;
  cursor: pointer;
  font-size: 12px;
}
.side-row:hover .title {
  color: var(--color-accent);
}
.rank {
  width: 16px;
  flex: none;
  font-weight: 700;
  color: var(--text-muted);
}
.rank.cur {
  color: #dc2626;
}
.dot {
  color: var(--text-muted);
}
.title {
  flex: 1;
  color: var(--text-primary);
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}
.h {
  color: var(--color-heat);
  font-size: 11px;
  font-weight: 600;
}

.loading,
.not-found {
  text-align: center;
  padding: 80px 0;
  color: var(--text-muted);
  font-size: 15px;
}

@media (max-width: 900px) {
  .detail-layout {
    flex-direction: column;
  }
  .detail-side {
    flex: 1 1 auto;
    width: 100%;
  }
}
</style>
