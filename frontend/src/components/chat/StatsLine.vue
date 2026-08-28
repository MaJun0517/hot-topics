<template>
  <div class="stats-line">
    <span class="item">第 <b>1</b> 回合 · <b>{{ stats.steps ?? 0 }}</b> 步</span>
    <span class="sep">|</span>
    <span class="item">输入 <b>{{ fmt(stats.usage?.input_tokens) }}</b> · 输出 <b>{{ fmt(stats.usage?.output_tokens) }}</b></span>
    <span v-if="stats.usage?.cache_read_tokens" class="sep">|</span>
    <span v-if="stats.usage?.cache_read_tokens" class="item">缓存 <b>{{ fmt(stats.usage.cache_read_tokens) }}</b></span>
    <span class="sep">|</span>
    <span class="item">成本 <b>¥{{ costStr }}</b></span>
  </div>
</template>

<script setup>
// 每轮统计行（数据来自后端 done 事件增强 payload）
import { computed } from 'vue'

const props = defineProps({
  stats: { type: Object, default: () => ({}) },
})

function fmt(n) {
  if (n == null) return '0'
  return n >= 1000 ? `${(n / 1000).toFixed(1)}k` : String(n)
}

const costStr = computed(() => {
  const c = props.stats.cost
  return c == null ? '—' : Number(c).toFixed(4)
})
</script>

<style scoped>
.stats-line {
  display: inline-flex;
  align-items: center;
  flex-wrap: wrap;
  gap: 6px;
  padding: 6px 12px;
  margin: 10px 0 2px;
  border-radius: 999px;
  background: var(--bg-tint);
  border: 1px solid var(--border-node);
  font-size: 12px;
  color: var(--text-muted);
  width: fit-content;
}
.stats-line .item b {
  color: var(--text-secondary);
  font-weight: 500;
}
.stats-line .sep {
  opacity: 0.6;
}
</style>
