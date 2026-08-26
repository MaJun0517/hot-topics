<template>
  <DashboardPanel title="AI 分析" icon="🤖">
    <div class="ai-block">
      <span class="ai-label">🔑 关键词</span>
      <div v-if="keywords.length" class="kw-row">
        <span v-for="k in keywords" :key="k" class="kw-tag">{{ k }}</span>
      </div>
      <span v-else class="ai-empty">暂无分析数据，运行「一键采集」后生成</span>
    </div>
    <div v-if="sentiment" class="ai-block">
      <span class="ai-label">💭 情感分布</span>
      <div class="sent-row">
        <span class="sent s-positive">😊 {{ sentiment.positive || 0 }}</span>
        <span class="sent s-neutral">😐 {{ sentiment.neutral || 0 }}</span>
        <span class="sent s-negative">😟 {{ sentiment.negative || 0 }}</span>
      </div>
    </div>
  </DashboardPanel>
</template>

<script setup>
import { computed } from 'vue'
import DashboardPanel from '../DashboardPanel.vue'

const props = defineProps({
  data: { type: Object, default: null },
})

const keywords = computed(() => (props.data?.top_keywords || []).slice(0, 8))
const sentiment = computed(() => props.data?.sentiment || null)
</script>

<style scoped>
.ai-block {
  margin-bottom: 12px;
}
.ai-block:last-child {
  margin-bottom: 0;
}
.ai-label {
  display: block;
  font-size: 11px;
  font-weight: 700;
  color: var(--text-muted);
  margin-bottom: 8px;
}
.kw-row {
  display: flex;
  flex-wrap: wrap;
  gap: 4px;
}
.kw-tag {
  font-size: 11px;
  padding: 2px 10px;
  border-radius: 10px;
  background: var(--bg-primary);
  border: 1px solid var(--border-color);
  color: var(--text-secondary);
}
.ai-empty {
  font-size: 12px;
  color: var(--text-muted);
}
.sent-row {
  display: flex;
  gap: 12px;
  font-size: 12px;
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
