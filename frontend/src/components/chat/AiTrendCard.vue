<template>
  <DashboardPanel title="AI 分析" :icon="Bot">
    <template #extra>
      <button class="ai-btn" :disabled="loading" @click="$emit('refresh')">
        {{ loading ? '分析中…' : (analysis?.data ? '重新分析' : '立即分析') }}
      </button>
    </template>

    <!-- 加载骨架（无空白闪烁：尺寸对齐真实内容） -->
    <div v-if="loading" class="ai-loading">
      <div class="skeleton sk-line" style="width: 92%"></div>
      <div class="skeleton sk-line" style="width: 58%"></div>
      <div class="skeleton sk-cloud"></div>
      <div class="skeleton sk-donut"></div>
      <div class="skeleton sk-line" style="width: 70%"></div>
    </div>

    <!-- 空态 -->
    <div v-else-if="!analysis?.data" class="ai-empty-block">
      <p class="ai-empty">暂无分析数据，点击右上「立即分析」生成今日趋势解读</p>
      <p v-if="lastCollected && lastCollected !== '从未'" class="ai-empty-sub">数据采集于 {{ lastCollected }}</p>
    </div>

    <!-- 数据态 -->
    <div v-else class="ai-content">
      <div class="ai-block">
        <span class="ai-label">📊 趋势解读</span>

        <!-- 旧形状兼容：单一 text -->
        <p v-if="trendInsight.text" class="ai-trend">{{ trendInsight.text }}</p>

        <!-- 新形状：热点（按平台）+ 新闻 -->
        <template v-else>
          <div v-if="hotPoints.length" class="insight-sec">
            <span class="insight-sub">🔥 热点趋势</span>
            <div v-for="(pt, i) in hotPoints" :key="'pt' + i" class="insight-point">
              <span class="insight-plabel">{{ pt.label }}</span>
              <span class="insight-ptext">{{ pt.text }}</span>
            </div>
          </div>
          <div v-if="trendNews" class="insight-sec">
            <span class="insight-sub">📰 新闻趋势</span>
            <p class="ai-trend">{{ trendNews }}</p>
          </div>
          <p v-if="!hotPoints.length && !trendNews" class="ai-trend">暂无趋势数据</p>
        </template>
      </div>

      <div v-if="analysis.data.keywords?.length" class="ai-block">
        <span class="ai-label">🔑 关键词</span>
        <WordCloud :words="analysis.data.keywords" height="120px" />
      </div>

      <div class="ai-block">
        <span class="ai-label">💭 情感分布</span>
        <DonutChart :data="sentimentData" height="120px" />
      </div>

      <div v-if="topRising.length" class="ai-block">
        <span class="ai-label">🚀 上升话题</span>
        <ul class="rise-list">
          <li v-for="(r, i) in topRising" :key="r.title + r.platform" class="rise-row">
            <span class="rise-rank" :class="{ top: i < 3 }">{{ i + 1 }}</span>
            <span class="rise-title">{{ r.title }}</span>
            <span v-if="r.growth_ratio != null" class="rise-grow">+{{ Math.round(r.growth_ratio * 100) }}%</span>
            <span class="rise-heat">{{ fmtHeat(r.heat) }}</span>
          </li>
        </ul>
      </div>

      <div class="ai-foot">
        <span class="ai-time">数据采集于 {{ lastCollected || '—' }}</span>
      </div>
    </div>
  </DashboardPanel>
</template>

<script setup>
import { computed } from 'vue'
import { Bot } from 'lucide-vue-next'
import DashboardPanel from '../DashboardPanel.vue'
import WordCloud from '../charts/WordCloud.vue'
import DonutChart from '../charts/DonutChart.vue'

const props = defineProps({
  analysis: { type: Object, default: null },
  loading: { type: Boolean, default: false },
  // 最近一次采集时间（父组件格式化：如「3 小时前」「从未」）
  lastCollected: { type: String, default: '' },
})
defineEmits(['refresh'])

const sentimentData = computed(() => {
  const s = props.analysis?.data?.sentiment || {}
  return [
    { name: '正面', value: s.positive || 0, itemStyle: { color: '#4caf50' } },
    { name: '中性', value: s.neutral || 0, itemStyle: { color: '#9e9e9e' } },
    { name: '负面', value: s.negative || 0, itemStyle: { color: '#f44336' } },
  ]
})

const topRising = computed(() => (props.analysis?.data?.rising_topics || []).slice(0, 5))

const trendInsight = computed(() => props.analysis?.data?.trend_insight || {})
const hotPoints = computed(() => {
  const hot = trendInsight.value.hot || {}
  if (Array.isArray(hot.points) && hot.points.length) return hot.points
  if (hot.overview) return [{ label: '整合', text: hot.overview }]  // 兼容旧形状
  return []
})
const trendNews = computed(() => trendInsight.value.news || '')

function fmtHeat(h) {
  if (h == null) return '—'
  if (h >= 10000) return (h / 10000).toFixed(1) + '万'
  return String(h)
}
</script>

<style scoped>
.ai-btn {
  font-size: 11px;
  padding: 3px 12px;
  border-radius: 12px;
  border: 1px solid var(--color-accent);
  color: var(--color-accent);
  background: transparent;
  cursor: pointer;
  transition: all 0.15s;
}
.ai-btn:hover:not(:disabled) {
  background: var(--color-accent);
  color: #fff;
}
.ai-btn:disabled {
  opacity: 0.5;
  cursor: not-allowed;
}

.ai-loading {
  display: flex;
  flex-direction: column;
  gap: 10px;
}
.ai-loading .skeleton {
  border-radius: 6px;
}
.sk-cloud {
  height: 56px;
}
.sk-donut {
  height: 100px;
  border-radius: 50% !important;
  width: 100px;
  align-self: center;
}

.ai-empty-block {
  padding: 20px 0;
}
.ai-empty {
  font-size: 12px;
  color: var(--text-muted);
  margin: 0;
  text-align: center;
}
.ai-empty-sub {
  font-size: 11px;
  color: var(--text-muted);
  margin: 6px 0 0;
  text-align: center;
}

.ai-block {
  margin-bottom: 14px;
}
.ai-block:last-child {
  margin-bottom: 0;
}
.ai-label {
  display: block;
  font-size: 12px;
  font-weight: 700;
  color: var(--text-muted);
  margin-bottom: 8px;
}
.ai-trend {
  font-size: 13.5px;
  line-height: 1.8;
  color: var(--text-secondary);
  margin: 0;
}

.insight-sec {
  margin-bottom: 10px;
}
.insight-sec:last-child {
  margin-bottom: 0;
}
.insight-sub {
  display: block;
  font-size: 11px;
  font-weight: 700;
  color: var(--color-accent);
  margin-bottom: 6px;
}
.insight-point {
  display: flex;
  gap: 6px;
  margin-bottom: 6px;
  line-height: 1.7;
}
.insight-plabel {
  flex: none;
  min-width: 60px;
  font-size: 12px;
  font-weight: 700;
  color: var(--color-accent);
  white-space: nowrap;
}
.insight-ptext {
  flex: 1;
  font-size: 12.5px;
  color: var(--text-secondary);
}

.rise-list {
  list-style: none;
  margin: 0;
  padding: 0;
}
.rise-row {
  display: flex;
  align-items: center;
  gap: 8px;
  padding: 7px 0;
  border-bottom: 1px solid var(--border-color);
}
.rise-row:last-child {
  border-bottom: none;
}
.rise-rank {
  flex: none;
  width: 16px;
  font-size: 11px;
  font-weight: 700;
  color: var(--text-muted);
  text-align: center;
  font-variant-numeric: tabular-nums;
}
.rise-rank.top {
  color: #dc2626;
}
.rise-title {
  flex: 1;
  font-size: 12px;
  color: var(--text-primary);
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}
.rise-grow {
  flex: none;
  font-size: 11px;
  font-weight: 700;
  color: var(--color-success);
}
.rise-heat {
  flex: none;
  font-size: 11px;
  color: var(--text-muted);
}

.ai-foot {
  display: flex;
  align-items: center;
  gap: 8px;
  margin-top: 12px;
  padding-top: 12px;
  border-top: 1px solid var(--border-color);
}
.ai-time {
  flex: 1;
  font-size: 11px;
  color: var(--text-muted);
}
</style>
