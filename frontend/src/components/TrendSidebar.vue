<template>
  <aside class="trend-sidebar">
    <div class="sidebar-header">
      <span class="sidebar-icon">🤖</span>
      <span>AI 趋势解读</span>
    </div>

    <div v-if="loading" class="sidebar-loading">分析中...</div>

    <template v-else-if="data && data.analyzed_count > 0">
      <!-- 趋势摘要 -->
      <div v-if="data.trend_summaries?.length" class="sidebar-block">
        <h4 class="block-title">📝 趋势摘要</h4>
        <p class="trend-text">{{ data.trend_summaries[0] }}</p>
      </div>

      <!-- 热门关键词 -->
      <div v-if="data.top_keywords?.length" class="sidebar-block">
        <h4 class="block-title">🔑 热门关键词</h4>
        <div class="keyword-cloud">
          <span
            class="kw-tag"
            v-for="(kw, idx) in data.top_keywords.slice(0, 10)"
            :key="idx"
            :style="{ fontSize: (14 - idx * 0.5) + 'px', opacity: 1 - idx * 0.06 }"
          >{{ kw }}</span>
        </div>
      </div>

      <!-- 情感分布 -->
      <div v-if="data.sentiment" class="sidebar-block">
        <h4 class="block-title">💭 情感分布</h4>
        <div class="sentiment-bar">
          <div class="bar-seg bar-positive" :style="{ flex: data.sentiment.positive || 0 }">
            {{ data.sentiment.positive ? ((data.sentiment.positive / data.analyzed_count * 100).toFixed(0) + '%') : '' }}
          </div>
          <div class="bar-seg bar-neutral" :style="{ flex: data.sentiment.neutral || 0 }">
            {{ data.sentiment.neutral ? ((data.sentiment.neutral / data.analyzed_count * 100).toFixed(0) + '%') : '' }}
          </div>
          <div class="bar-seg bar-negative" :style="{ flex: data.sentiment.negative || 0 }">
            {{ data.sentiment.negative ? ((data.sentiment.negative / data.analyzed_count * 100).toFixed(0) + '%') : '' }}
          </div>
        </div>
        <div class="sentiment-legend">
          <span class="legend-positive">😊 {{ data.sentiment.positive || 0 }}</span>
          <span class="legend-neutral">😐 {{ data.sentiment.neutral || 0 }}</span>
          <span class="legend-negative">😟 {{ data.sentiment.negative || 0 }}</span>
        </div>
      </div>
    </template>

    <div v-else class="sidebar-empty">
      <p>暂无 AI 分析数据</p>
      <p class="hint">运行 python manage.py analyze_hot 生成</p>
    </div>
  </aside>
</template>

<script setup>
import { ref, watch, onMounted } from 'vue'
import { getTrends } from '../api'

const props = defineProps({
  platform: { type: String, default: null },
})

const data = ref(null)
const loading = ref(false)

async function fetchTrends() {
  loading.value = true
  try {
    data.value = await getTrends(props.platform)
  } catch {
    data.value = null
  } finally {
    loading.value = false
  }
}

watch(() => props.platform, fetchTrends)
onMounted(fetchTrends)
</script>

<style scoped>
.trend-sidebar {
  background: var(--bg-card);
  border-radius: var(--radius-card);
  padding: 22px;
  box-shadow: var(--shadow-card);
  position: sticky;
  top: 80px;
  font-size: 13px;
}
.sidebar-header {
  display: flex;
  align-items: center;
  gap: 8px;
  font-size: 16px;
  font-weight: 700;
  color: var(--text-primary);
  padding-bottom: 14px;
  margin-bottom: 14px;
  border-bottom: 2px solid var(--border-color);
}
.sidebar-icon {
  font-size: 20px;
}
.sidebar-loading {
  text-align: center;
  padding: 30px 0;
  color: var(--text-muted);
}
.sidebar-block {
  margin-bottom: 18px;
}
.block-title {
  font-size: 12px;
  font-weight: 700;
  color: var(--text-muted);
  text-transform: uppercase;
  letter-spacing: 0.5px;
  margin-bottom: 8px;
}
.trend-text {
  font-size: 13px;
  line-height: 1.75;
  color: var(--text-secondary);
}
.keyword-cloud {
  display: flex;
  flex-wrap: wrap;
  gap: 5px;
}
.kw-tag {
  display: inline-block;
  padding: 2px 10px;
  border-radius: 10px;
  background: var(--bg-primary);
  color: var(--text-secondary);
  border: 1px solid var(--border-color);
  font-weight: 500;
}

/* Sentiment bar */
.sentiment-bar {
  display: flex;
  height: 20px;
  border-radius: 10px;
  overflow: hidden;
  margin-bottom: 8px;
}
.bar-seg {
  display: flex;
  align-items: center;
  justify-content: center;
  font-size: 10px;
  font-weight: 700;
  color: #fff;
  min-width: 0;
}
.bar-positive { background: #4caf50; }
.bar-neutral  { background: #9e9e9e; }
.bar-negative { background: #f44336; }
.sentiment-legend {
  display: flex;
  gap: 16px;
  font-size: 12px;
  color: var(--text-muted);
}
.legend-positive, .legend-negative, .legend-neutral {
  display: flex;
  align-items: center;
  gap: 3px;
}

.sidebar-empty {
  text-align: center;
  padding: 24px 0;
  color: var(--text-muted);
}
.sidebar-empty .hint {
  font-size: 11px;
  margin-top: 6px;
  opacity: 0.7;
  font-family: monospace;
}
</style>
