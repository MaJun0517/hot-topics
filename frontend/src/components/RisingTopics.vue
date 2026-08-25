<template>
  <section class="rising-block">
    <div class="rising-head">
      <span class="rising-title-icon">🔥</span>
      <h3 class="rising-title">上升话题</h3>
      <span class="rising-sub">新上榜 / 快速升温</span>
    </div>
    <div v-if="loading" class="rising-loading">加载中...</div>
    <div v-else-if="items.length === 0" class="rising-empty">暂无上升话题</div>
    <ul v-else class="rising-list">
      <li v-for="(r, i) in items.slice(0, 6)" :key="i" class="rising-item">
        <span class="rising-rank">{{ i + 1 }}</span>
        <span class="rising-name">{{ r.title }}</span>
        <span class="rising-tag">{{ r.platform }}</span>
        <span class="rising-heat">{{ fmtHeat(r.heat) }}</span>
        <span class="rising-growth">▲ {{ (r.growth_ratio * 100).toFixed(0) }}%</span>
      </li>
    </ul>
  </section>
</template>

<script setup>
import { ref, onMounted } from 'vue'
import api from '../api'

const items = ref([])
const loading = ref(false)

onMounted(async () => {
  loading.value = true
  try {
    const data = await api.get('/collection-status/').then(r => r.data)
    items.value = data.rising_topics || []
  } catch {
    items.value = []
  } finally {
    loading.value = false
  }
})

function fmtHeat(h) {
  if (h == null) return '—'
  if (h >= 10000) return (h / 10000).toFixed(1) + '万'
  return String(h)
}
</script>

<style scoped>
.rising-block {
  background: var(--bg-card);
  border: 1px solid var(--border-color);
  border-radius: var(--radius-card);
  padding: 16px;
  margin-bottom: 16px;
}
.rising-head {
  display: flex;
  align-items: center;
  gap: 8px;
  margin-bottom: 10px;
}
.rising-title-icon {
  font-size: 18px;
}
.rising-title {
  font-size: 15px;
  font-weight: 700;
  color: var(--text-primary);
  margin: 0;
}
.rising-sub {
  font-size: 11px;
  color: var(--text-muted);
}
.rising-list {
  list-style: none;
  margin: 0;
  padding: 0;
}
.rising-item {
  display: flex;
  align-items: center;
  gap: 8px;
  padding: 6px 2px;
  border-bottom: 1px solid var(--border-color);
  font-size: 13px;
}
.rising-item:last-child {
  border-bottom: none;
}
.rising-rank {
  width: 20px;
  height: 20px;
  border-radius: 6px;
  background: #fef2f2;
  color: #dc2626;
  font-size: 11px;
  font-weight: 700;
  display: flex;
  align-items: center;
  justify-content: center;
  flex-shrink: 0;
}
.rising-name {
  flex: 1;
  color: var(--text-primary);
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}
.rising-tag {
  font-size: 11px;
  color: var(--text-muted);
  background: var(--bg-primary);
  padding: 1px 7px;
  border-radius: 8px;
}
.rising-heat {
  font-size: 12px;
  font-weight: 600;
  color: var(--text-secondary);
}
.rising-growth {
  font-size: 11px;
  color: #dc2626;
  font-weight: 600;
}
.rising-loading,
.rising-empty {
  color: var(--text-muted);
  font-size: 13px;
  padding: 8px 0;
}
</style>
