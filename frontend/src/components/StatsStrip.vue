<template>
  <div class="stats-cards">
    <div v-for="cell in cells" :key="cell.key" class="stat-card">
      <div class="stat-nums">
        <template v-if="cell.nums">
          <template v-for="(n, i) in cell.nums" :key="i">
            <span class="stat-num" :class="n.tone">{{ n.v }}</span>
            <span v-if="i < cell.nums.length - 1" class="stat-sep">·</span>
          </template>
        </template>
        <span v-else class="stat-num" :class="cell.tone">{{ cell.display }}</span>
      </div>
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
const peakHeat = useCountUp(() => props.stats.peakHeat ?? 0)
const addedToday = useCountUp(() => props.stats.addedToday ?? 0)
const lastCollected = computed(() => props.stats.lastCollected || '—')
const lastCollectedMinutes = computed(() => props.stats.lastCollectedMinutes ?? null)

function fmtLarge(n) {
  if (n >= 100000000) return (n / 100000000).toFixed(1) + '亿'
  if (n >= 10000) return (n / 10000).toFixed(1) + '万'
  return String(n)
}

// 采集时间着色：≤1h 绿 / 1-3h 橙 / >3h 红 / 未知不着色
function collectedTone(minutes) {
  if (minutes == null) return ''
  if (minutes < 60) return 'ok'
  if (minutes < 180) return 'heat'
  return 'error'
}

const cells = computed(() => [
  { key: 'collected', label: '采集时间', display: lastCollected.value, tone: collectedTone(lastCollectedMinutes.value) },
  { key: 'peak', label: '峰值热度', display: fmtLarge(peakHeat.value), tone: 'heat' },
  { key: 'added', label: '今日新增', display: addedToday.value },
  { key: 'total', label: '在榜热点', display: total.value },
  // 接入平台 + 源正常 合并一张卡，水平排列（5 · 8）
  { key: 'platforms', label: '接入平台 · 源正常', nums: [{ v: platformCount.value }, { v: healthy.value, tone: 'ok' }] },
])
</script>

<style scoped>
.stats-cards {
  display: grid;
  grid-template-columns: repeat(5, 1fr);
  gap: 10px;
  margin: 0 0 12px;
}
.stat-card {
  background: var(--bg-card);
  border: 1px solid var(--border-color);
  border-radius: var(--radius-card);
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  gap: 2px;
  padding: 10px 12px;
  box-shadow: var(--shadow-card);
  transition: transform 0.2s ease, box-shadow 0.2s ease, border-color 0.2s ease;
}
.stat-card:hover {
  transform: translateY(-2px);
  box-shadow: var(--shadow-card-hover);
  border-color: var(--color-accent);
}
.stat-num {
  font-size: 20px;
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
.stat-num.error {
  color: var(--color-error);
}
.stat-nums {
  display: flex;
  align-items: baseline;
  gap: 12px;
}
.stat-sep {
  color: var(--text-muted);
  font-size: 14px;
}
.stat-label {
  font-size: 11px;
  color: var(--text-muted);
}
</style>
