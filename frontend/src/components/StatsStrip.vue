<template>
  <div class="stats-cards">
    <div v-for="cell in cells" :key="cell.key" class="stat-card">
      <span class="stat-num" :class="cell.tone">{{ cell.display }}</span>
      <span class="stat-label">{{ cell.label }}</span>
    </div>
  </div>
</template>

<script setup>
import { computed } from 'vue'
import { useCountUp } from '../composables/useCountUp'

const props = defineProps({
  stats: { type: Object, default: () => ({}) },
})

const total = useCountUp(() => props.stats.total ?? 0)
const platformCount = useCountUp(() => props.stats.platformCount ?? 0)
const healthy = useCountUp(() => props.stats.healthy ?? 0)
const totalHeat = useCountUp(() => props.stats.totalHeat ?? 0)
const addedToday = useCountUp(() => props.stats.addedToday ?? 0)

function fmtLarge(n) {
  if (n >= 100000000) return (n / 100000000).toFixed(1) + '亿'
  if (n >= 10000) return (n / 10000).toFixed(1) + '万'
  return String(n)
}

const cells = computed(() => [
  { key: 'total', label: '今日热点', display: total.value },
  { key: 'platform', label: '接入平台', display: platformCount.value },
  { key: 'healthy', label: '源正常', display: healthy.value, tone: 'ok' },
  { key: 'heat', label: '总热度', display: fmtLarge(totalHeat.value) },
  { key: 'added', label: '今日新增', display: addedToday.value, tone: 'heat' },
])
</script>

<style scoped>
.stats-cards {
  display: grid;
  grid-template-columns: repeat(5, 1fr);
  gap: 12px;
  margin: 0 20px 24px;
}
.stat-card {
  background: var(--bg-card);
  border: 1px solid var(--border-color);
  border-radius: var(--radius-card);
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  gap: 4px;
  padding: 18px 12px;
  box-shadow: var(--shadow-card);
  transition: transform 0.2s ease, box-shadow 0.2s ease, border-color 0.2s ease;
}
.stat-card:hover {
  transform: translateY(-3px);
  box-shadow: var(--shadow-card-hover);
  border-color: var(--color-accent);
}
.stat-num {
  font-size: 26px;
  font-weight: 700;
  color: var(--text-primary);
  font-variant-numeric: tabular-nums;
}
.stat-num.ok {
  color: var(--color-success);
}
.stat-num.heat {
  color: var(--color-heat);
}
.stat-label {
  font-size: 12px;
  color: var(--text-muted);
}
@media (max-width: 700px) {
  .stats-cards {
    grid-template-columns: repeat(2, 1fr);
    margin: 0 0 16px;
  }
}
</style>
