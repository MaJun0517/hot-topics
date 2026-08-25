<template>
  <div class="container detail-page">
    <div v-if="loading" class="loading">加载中...</div>
    <template v-else-if="article">
      <router-link to="/" class="back-link">← 返回首页</router-link>
      <article class="detail-card">
        <div class="detail-header">
          <span class="platform-badge" :style="{ background: article.platform_color }">
            {{ article.platform_icon }} {{ article.platform_name }}
          </span>
          <span class="heat" :style="{ color: article.platform_color }">
            🔥 {{ article.heat_score >= 10000 ? (article.heat_score / 10000).toFixed(0) + '万' : article.heat_score }}热度
          </span>
        </div>
        <h1 class="detail-title">{{ article.title }}</h1>
        <time class="detail-time">{{ new Date(article.published_at).toLocaleString('zh-CN') }}</time>
        <div class="detail-summary">{{ article.summary }}</div>

        <!-- AI 分析区域 -->
        <div v-if="hasAiAnalysis" class="ai-section">
          <div class="ai-section-header">
            <span class="ai-icon">🤖</span>
            <span>AI 分析</span>
          </div>
          <!-- 关键词 -->
          <div v-if="article.ai_keywords?.length" class="ai-keywords">
            <span class="ai-label">关键词</span>
            <span
              class="ai-keyword-tag"
              v-for="(kw, idx) in article.ai_keywords"
              :key="idx"
            >{{ kw }}</span>
          </div>
          <!-- 情感倾向 -->
          <div v-if="article.ai_sentiment" class="ai-sentiment">
            <span class="ai-label">情感倾向</span>
            <span
              class="sentiment-badge"
              :class="'sentiment-' + article.ai_sentiment"
            >{{ sentimentLabel(article.ai_sentiment) }}</span>
          </div>
          <!-- AI 摘要 -->
          <div v-if="article.ai_summary" class="ai-summary-block">
            <span class="ai-label">趋势解读</span>
            <p class="ai-summary-text">{{ article.ai_summary }}</p>
          </div>
        </div>

        <!-- 热度轨迹 -->
        <div v-if="trajectory.length >= 2" class="trajectory-block">
          <div class="trajectory-head">
            <span class="ai-icon">📈</span>
            <span>热度轨迹</span>
            <span class="trajectory-trend" :class="trendClass">
              {{ trendText }}
            </span>
          </div>
          <svg class="trajectory-svg" viewBox="0 0 300 60" preserveAspectRatio="none">
            <polyline
              :points="points"
              fill="none"
              stroke="#2563eb"
              stroke-width="2"
              stroke-linejoin="round"
              stroke-linecap="round"
            />
            <circle
              v-for="(p, i) in svgPoints"
              :key="i"
              :cx="p.x"
              :cy="p.y"
              r="2.5"
              fill="#2563eb"
            />
          </svg>
        </div>

        <a
          v-if="article.source_url"
          :href="article.source_url"
          target="_blank"
          rel="noopener"
          class="source-link"
        >
          查看原文 →
        </a>
      </article>
    </template>
    <div v-else class="not-found">文章不存在</div>
  </div>
</template>

<script setup>
import { ref, computed, onMounted } from 'vue'
import { useRoute } from 'vue-router'
import { getArticle } from '../api'

const route = useRoute()
const article = ref(null)
const loading = ref(true)

const hasAiAnalysis = computed(() =>
  article.value?.ai_keywords?.length ||
  article.value?.ai_sentiment ||
  article.value?.ai_summary
)

const trajectory = computed(() => article.value?.heat_trajectory || [])

const svgPoints = computed(() => {
  const t = trajectory.value
  if (t.length < 2) return []
  const heats = t.map(p => p.heat)
  const min = Math.min(...heats)
  const max = Math.max(...heats)
  const range = max - min || 1
  const W = 300
  const H = 60
  return t.map((p, i) => ({
    x: (i / (t.length - 1)) * W,
    y: H - 6 - ((p.heat - min) / range) * (H - 12),
  }))
})

const points = computed(() => svgPoints.value.map(p => `${p.x},${p.y}`).join(' '))

const trendClass = computed(() => {
  const t = trajectory.value
  if (t.length < 2) return 'flat'
  const first = t[0].heat
  const last = t[t.length - 1].heat
  if (last > first * 1.05) return 'up'
  if (last < first * 0.95) return 'down'
  return 'flat'
})

const trendText = computed(() => {
  const map = { up: '▲ 上升', down: '▼ 下降', flat: '— 平稳' }
  return map[trendClass.value]
})

function sentimentLabel(s) {
  const map = { positive: '😊 正面', negative: '😟 负面', neutral: '😐 中性' }
  return map[s] || s
}

onMounted(async () => {
  try {
    article.value = await getArticle(route.params.id)
  } catch {
    article.value = null
  } finally {
    loading.value = false
  }
})
</script>

<style scoped>
.detail-page {
  max-width: 780px;
}
.back-link {
  display: inline-block;
  margin-bottom: 20px;
  font-size: 14px;
  color: var(--text-secondary);
}
.back-link:hover {
  color: var(--text-primary);
}
.detail-card {
  background: var(--bg-card);
  border-radius: var(--radius-card);
  padding: 28px;
  box-shadow: var(--shadow-card);
}
.detail-header {
  display: flex;
  align-items: center;
  gap: 12px;
  margin-bottom: 16px;
}
.platform-badge {
  color: #fff;
  font-size: 12px;
  padding: 3px 10px;
  border-radius: 10px;
}
.heat {
  font-size: 13px;
  font-weight: 600;
}
.detail-title {
  font-size: 24px;
  font-weight: 700;
  line-height: 1.4;
  color: var(--text-primary);
  margin-bottom: 12px;
}
.detail-time {
  font-size: 13px;
  color: var(--text-muted);
  display: block;
  margin-bottom: 20px;
}
.detail-summary {
  font-size: 15px;
  line-height: 1.8;
  color: var(--text-secondary);
  margin-bottom: 24px;
}
.source-link {
  display: inline-block;
  color: var(--tab-active-bg);
  font-size: 14px;
  font-weight: 500;
  padding: 8px 16px;
  border: 1px solid var(--border-color);
  border-radius: 8px;
  transition: all 0.2s;
}
.source-link:hover {
  border-color: var(--tab-active-bg);
}
.loading, .not-found {
  text-align: center;
  padding: 80px 0;
  color: var(--text-muted);
  font-size: 15px;
}

/* ---- AI Analysis ---- */
.ai-section {
  background: var(--bg-primary);
  border-radius: 10px;
  padding: 20px;
  margin-bottom: 24px;
  border: 1px solid var(--border-color);
}
.ai-section-header {
  display: flex;
  align-items: center;
  gap: 8px;
  font-size: 14px;
  font-weight: 700;
  color: var(--text-primary);
  margin-bottom: 14px;
}
.ai-icon {
  font-size: 18px;
}
.ai-label {
  font-size: 11px;
  font-weight: 600;
  color: var(--text-muted);
  margin-right: 8px;
  text-transform: uppercase;
}
.ai-keywords {
  display: flex;
  align-items: center;
  flex-wrap: wrap;
  gap: 6px;
  margin-bottom: 12px;
}
.ai-keyword-tag {
  font-size: 12px;
  padding: 2px 10px;
  border-radius: 10px;
  background: var(--tab-active-bg);
  color: var(--tab-active-text);
  font-weight: 500;
}
.ai-sentiment {
  display: flex;
  align-items: center;
  margin-bottom: 12px;
}
.sentiment-badge {
  font-size: 13px;
  padding: 3px 12px;
  border-radius: 10px;
  font-weight: 600;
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
.ai-summary-block {
  margin-top: 8px;
}
.ai-summary-text {
  font-size: 13.5px;
  line-height: 1.7;
  color: var(--text-secondary);
  margin-top: 4px;
}
.trajectory-block {
  border: 1px solid var(--border-color);
  border-radius: 10px;
  padding: 14px 16px;
  margin-bottom: 24px;
}
.trajectory-head {
  display: flex;
  align-items: center;
  gap: 8px;
  font-size: 13px;
  font-weight: 700;
  color: var(--text-primary);
  margin-bottom: 10px;
}
.trajectory-trend {
  font-size: 11px;
  font-weight: 600;
  padding: 1px 8px;
  border-radius: 8px;
  margin-left: 4px;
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
.trajectory-svg {
  width: 100%;
  height: 60px;
}
</style>
