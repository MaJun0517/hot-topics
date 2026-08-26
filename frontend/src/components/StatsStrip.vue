<template>
  <div class="stats-strip">
    <div v-for="cell in cells" :key="cell.key" class="stat">
      <span class="stat-num" :class="cell.tone">{{ cell.display }}</span>
      <span class="stat-label">{{ cell.label }}</span>
    </div>
    <div v-if="sparkline.length > 1" class="stat spark-cell">
      <svg class="spark" viewBox="0 0 120 32" preserveAspectRatio="none">
        <polyline
          :points="sparkPoints"
          fill="none"
          stroke="var(--color-heat)"
          stroke-width="1.6"
          stroke-linejoin="round"
        />
      </svg>
      <span class="stat-label">近 7 日热度</span>
    </div>
    <router-link to="/collection" class="stat-link">采集状态 ›</router-link>
  </div>
</template>

<script setup>
import { computed } from 'vue'
import { useCountUp } from '../composables/useCountUp'

const props = defineProps({
  stats: { type: Object, default: () => ({}) },
  sparkline: { type: Array, default: () => [] },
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

const sparkPoints = computed(() => {
  const vals = props.sparkline.map(d => d.value)
  if (vals.length < 2) return ''
  const min = Math.min(...vals)
  const max = Math.max(...vals)
  const range = max - min || 1
  const W = 120
  const H = 28
  return vals
    .map((v, i) => `${(i / (vals.length - 1)) * W},${H - 3 - ((v - min) / range) * (H - 6)}`)
    .join(' ')
})
</script>

<style scoped>
.stats-strip {
  display: flex;
  align-items: stretch;
  gap: 1px;
  background: var(--border-color);
  border: 1px solid var(--border-color);
  border-radius: var(--radius-card);
  overflow: hidden;
  margin: 0 20px 24px;
}
.stat {
  flex: 1;
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  gap: 4px;
  padding: 16px 12px;
  background: var(--bg-card);
  min-width: 0;
}
.stat-num {
  font-size: 24px;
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
.spark-cell {
  min-width: 120px;
}
.spark {
  width: 100%;
  height: 28px;
}
.stat-link {
  flex: none;
  display: flex;
  align-items: center;
  padding: 0 18px;
  background: var(--bg-card);
  font-size: 13px;
  color: var(--color-accent);
  white-space: nowrap;
}
.stat-link:hover {
  background: var(--bg-card-hover);
}
@media (max-width: 700px) {
  .stats-strip {
    flex-wrap: wrap;
    margin: 0 0 16px;
  }
  .stat {
    flex: 1 1 40%;
  }
  .stat-link {
    flex: 1 1 100%;
    justify-content: center;
    padding: 12px;
  }
}
</style>
