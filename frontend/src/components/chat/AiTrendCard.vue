<template>
  <DashboardPanel title="AI 分析" :icon="Bot">
    <template #extra>
      <button class="ai-btn" :disabled="loading" @click="$emit('refresh')">
        {{ loading ? '分析中…' : (analysis?.data ? '重新分析' : '立即分析') }}
      </button>
    </template>

    <!-- 加载骨架 -->
    <div v-if="loading" class="ai-loading">
      <div class="skeleton sk-line" style="width: 92%"></div>
      <div class="skeleton sk-line" style="width: 76%"></div>
      <div class="skeleton sk-cloud"></div>
      <div class="skeleton sk-line" style="width: 58%"></div>
    </div>

    <!-- 空态 -->
    <div v-else-if="!analysis?.data" class="ai-empty-block">
      <p class="ai-empty">暂无分析数据，点击右上「立即分析」生成今日趋势解读</p>
      <p v-if="lastCollected && lastCollected !== '从未'" class="ai-empty-sub">数据采集于 {{ lastCollected }}</p>
    </div>

    <!-- 数据态：分点解读 + 标签云 + 上升话题 -->
    <div v-else class="ai-content">
      <div class="ai-block">
        <span class="ai-label">趋势解读</span>
        <template v-if="hotPoints.length || newsText">
          <p v-for="(pt, i) in displayHotPoints" :key="'h' + i" class="insight-point">
            <span v-if="pt.label" class="insight-plabel">{{ pt.label }}</span>
            <span class="insight-ptext">{{ pt.text }}</span>
          </p>
          <p v-if="newsText" class="insight-point">
            <span class="insight-plabel">新闻</span>
            <span class="insight-ptext">{{ condensedNews }}</span>
          </p>
        </template>
        <p v-else class="ai-trend">暂无趋势数据</p>
      </div>

      <div v-if="analysis.data.keywords?.length" class="ai-block">
        <span class="ai-label">关键词</span>
        <WordCloud :words="analysis.data.keywords" height="110px" />
      </div>

      <div v-if="topRising.length" class="ai-block">
        <span class="ai-label">上升话题</span>
        <ul class="rise-list">
          <li v-for="(r, i) in topRising" :key="r.title + r.platform" class="rise-row">
            <span class="rise-rank" :class="{ top: i < 3 }">{{ i + 1 }}</span>
            <span class="rise-title">{{ r.title }}</span>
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

const props = defineProps({
  analysis: { type: Object, default: null },
  loading: { type: Boolean, default: false },
  // 最近一次采集时间（父组件格式化：如「3 小时前」「从未」）
  lastCollected: { type: String, default: '' },
})
defineEmits(['refresh'])

const topRising = computed(() => (props.analysis?.data?.rising_topics || []).slice(0, 3))

const trendInsight = computed(() => props.analysis?.data?.trend_insight || {})
const hotPoints = computed(() => {
  const hot = trendInsight.value.hot || {}
  if (Array.isArray(hot.points) && hot.points.length) return hot.points
  if (hot.overview) return [{ label: '整合', text: hot.overview }]  // 兼容旧形状
  return []
})
const newsText = computed(() => trendInsight.value.news || '')

// 精简长文本：按句切分，累计不超过 maxLen 字（至少保留第一句），超出补省略号
function condense(text, maxLen = 80) {
  if (!text) return ''
  const sentences = text.split(/(?<=[。！？；])/).filter(s => s.trim())
  let out = ''
  for (const s of sentences) {
    if (out && out.length + s.length > maxLen) break
    out += s
    if (out.length >= maxLen) break
  }
  if (!out) out = sentences[0] || ''
  return out.length < text.length ? out.replace(/[。！？；]+$/, '') + '…' : out
}
// 展示用分点：每点文本截短，控制面板高度
const displayHotPoints = computed(() =>
  hotPoints.value.map(pt => ({ label: pt.label || '', text: condense(pt.text) }))
)
const condensedNews = computed(() => condense(newsText.value))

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
  font-size: 14px;
  line-height: 1.8;
  color: var(--text-secondary);
  margin: 0;
}

/* 分点解读：标签行内融入正文，不占独立列 */
.insight-point {
  font-size: 14px;
  line-height: 1.75;
  color: var(--text-primary);
  margin: 0 0 10px;
}
.insight-point:last-child {
  margin-bottom: 0;
}
.insight-plabel {
  font-size: 14px;
  font-weight: 700;
  color: var(--color-accent);
  margin-right: 8px;
}
.insight-ptext {
  font-size: 14px;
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
