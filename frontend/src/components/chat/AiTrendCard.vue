<template>
  <DashboardPanel title="AI 趋势解读" icon="🤖">
    <p v-if="summary" class="trend-text">{{ summary }}</p>
    <div v-if="keywords.length" class="kw-row">
      <span v-for="k in keywords" :key="k" class="kw-tag">{{ k }}</span>
    </div>
    <div v-if="sentiment" class="sent-row">
      <span class="sent s-positive">😊 {{ sentiment.positive || 0 }}</span>
      <span class="sent s-neutral">😐 {{ sentiment.neutral || 0 }}</span>
      <span class="sent s-negative">😟 {{ sentiment.negative || 0 }}</span>
    </div>
  </DashboardPanel>
</template>

<script setup>
import { computed } from 'vue'
import DashboardPanel from '../DashboardPanel.vue'

const props = defineProps({
  data: { type: Object, default: null },
})

const summary = computed(() => props.data?.trend_summaries?.[0] || '')
const keywords = computed(() => (props.data?.top_keywords || []).slice(0, 8))
const sentiment = computed(() => props.data?.sentiment || null)
</script>

<style scoped>
.trend-text {
  font-size: 12px;
  line-height: 1.75;
  color: var(--text-secondary);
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
  background: var(--bg-primary);
  border: 1px solid var(--border-color);
  color: var(--text-secondary);
}
.sent-row {
  display: flex;
  gap: 12px;
  font-size: 11px;
  color: var(--text-muted);
}
.sent.s-positive {
  color: var(--color-success);
}
.sent.s-neutral {
  color: var(--text-muted);
}
.sent.s-negative {
  color: var(--color-error);
}
</style>
