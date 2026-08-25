<template>
  <div class="collection-page">
    <h2 class="page-head">📊 采集状态</h2>

    <div v-if="error" class="error-msg">{{ error }}</div>

    <div class="block">
      <h3 class="block-title">数据源健康</h3>
      <div v-if="loading" class="loading">加载中...</div>
      <div v-else-if="sources.length === 0" class="empty">暂无启用数据源</div>
      <div v-else class="source-grid">
        <div v-for="s in sources" :key="s.slug" class="source-card" :class="{ stale: isStale(s) }">
          <div class="source-head">
            <span class="source-name">{{ s.name }}</span>
            <span class="source-platform">{{ s.platform }}</span>
            <span class="source-status" :class="statusClass(s)">
              {{ statusText(s) }}
            </span>
          </div>
          <div class="source-meta">
            <span>类型：{{ typeText(s.source_type) }}</span>
            <span>最近采集：{{ relativeTime(s.last_collected_at) }}</span>
          </div>
          <div class="source-chain">
            链路：<code>{{ (s.backend_chain || []).join(' → ') }}</code>
          </div>
          <div v-if="s.last_result && hasResult(s)" class="source-result">
            <span v-if="s.last_result.count != null">条数 {{ s.last_result.count }}</span>
            <span v-if="s.last_result.latency_ms != null">耗时 {{ s.last_result.latency_ms }}ms</span>
            <span v-if="s.last_result.error" class="result-error">错误：{{ s.last_result.error }}</span>
          </div>
        </div>
      </div>
    </div>

    <div class="block">
      <h3 class="block-title">🔥 上升话题</h3>
      <div v-if="rising.length === 0" class="empty">暂无上升话题（需持续采集积累热度快照）</div>
      <ul v-else class="rising-list">
        <li v-for="(r, i) in rising" :key="i" class="rising-item">
          <span class="rising-rank">{{ i + 1 }}</span>
          <span class="rising-title">{{ r.title }}</span>
          <span class="rising-platform">{{ r.platform }}</span>
          <span class="rising-heat">{{ fmtHeat(r.heat) }}</span>
          <span class="rising-growth">{{ (r.growth_ratio * 100).toFixed(0) }}%</span>
        </li>
      </ul>
    </div>
  </div>
</template>

<script setup>
import { ref, onMounted } from 'vue'
import api from '../api'

const sources = ref([])
const rising = ref([])
const loading = ref(false)
const error = ref('')

onMounted(async () => {
  loading.value = true
  try {
    const data = await api.get('/collection-status/').then(r => r.data)
    sources.value = data.sources || []
    rising.value = data.rising_topics || []
  } catch (e) {
    error.value = '加载失败：' + (e.response?.data?.detail || e.message)
  } finally {
    loading.value = false
  }
})

function relativeTime(iso) {
  if (!iso) return '从未采集'
  const t = new Date(iso).getTime()
  const diff = Date.now() - t
  const min = Math.floor(diff / 60000)
  if (min < 1) return '刚刚'
  if (min < 60) return `${min} 分钟前`
  const hr = Math.floor(min / 60)
  if (hr < 24) return `${hr} 小时前`
  return `${Math.floor(hr / 24)} 天前`
}

function typeText(t) {
  return { hotlist_page: '热榜页', agent_reach: 'Agent-Reach', keyword_search: '关键词', rss: 'RSS' }[t] || t || '—'
}

function isStale(s) {
  return !!s.last_collected_at && Date.now() - new Date(s.last_collected_at).getTime() > 24 * 3600 * 1000
}

function statusClass(s) {
  const r = s.last_result
  if (!r) return 'unknown'
  if (r.error) return 'error'
  return 'ok'
}

function statusText(s) {
  const r = s.last_result
  if (!r) return '未采集'
  if (r.error) return '失败'
  return '正常'
}

function hasResult(s) {
  const r = s.last_result
  return !!(r && (r.count != null || r.latency_ms != null || r.error))
}

function fmtHeat(h) {
  if (h == null) return '—'
  if (h >= 10000) return (h / 10000).toFixed(1) + '万'
  return String(h)
}
</script>

<style scoped>
.collection-page {
  max-width: 960px;
  margin: 0 auto;
}
.page-head {
  font-size: 20px;
  color: var(--text-primary);
  margin-bottom: 16px;
}
.block {
  background: var(--bg-card);
  border: 1px solid var(--border-color);
  border-radius: var(--radius-card);
  padding: 18px;
  margin-bottom: 20px;
}
.block-title {
  font-size: 15px;
  color: var(--text-primary);
  margin-bottom: 12px;
}
.source-grid {
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(280px, 1fr));
  gap: 12px;
}
.source-card {
  border: 1px solid var(--border-color);
  border-radius: 10px;
  padding: 12px 14px;
}
.source-card.stale {
  border-color: #f59e0b;
}
.source-head {
  display: flex;
  align-items: center;
  gap: 8px;
  margin-bottom: 8px;
}
.source-name {
  font-weight: 600;
  font-size: 14px;
  color: var(--text-primary);
}
.source-platform {
  font-size: 12px;
  color: var(--text-muted);
  background: var(--bg-primary);
  padding: 1px 8px;
  border-radius: 8px;
}
.source-status {
  margin-left: auto;
  font-size: 12px;
  padding: 1px 8px;
  border-radius: 8px;
}
.source-status.ok {
  background: #ecfdf5;
  color: #059669;
}
.source-status.error {
  background: #fef2f2;
  color: #dc2626;
}
.source-status.unknown {
  background: var(--bg-primary);
  color: var(--text-muted);
}
.source-meta {
  display: flex;
  gap: 12px;
  font-size: 12px;
  color: var(--text-secondary);
}
.source-chain {
  font-size: 12px;
  color: var(--text-muted);
  margin-top: 6px;
}
.source-chain code {
  background: var(--bg-primary);
  padding: 1px 6px;
  border-radius: 6px;
}
.source-result {
  display: flex;
  gap: 12px;
  font-size: 12px;
  color: var(--text-secondary);
  margin-top: 6px;
}
.result-error {
  color: #dc2626;
}
.rising-list {
  list-style: none;
  padding: 0;
  margin: 0;
}
.rising-item {
  display: flex;
  align-items: center;
  gap: 10px;
  padding: 8px 4px;
  border-bottom: 1px solid var(--border-color);
  font-size: 14px;
}
.rising-item:last-child {
  border-bottom: none;
}
.rising-rank {
  width: 22px;
  height: 22px;
  border-radius: 6px;
  background: var(--color-accent);
  color: #fff;
  font-size: 12px;
  display: flex;
  align-items: center;
  justify-content: center;
  flex-shrink: 0;
}
.rising-title {
  flex: 1;
  color: var(--text-primary);
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}
.rising-platform {
  font-size: 12px;
  color: var(--text-muted);
  background: var(--bg-primary);
  padding: 1px 8px;
  border-radius: 8px;
}
.rising-heat {
  font-size: 13px;
  color: var(--text-secondary);
  font-weight: 600;
}
.rising-growth {
  font-size: 12px;
  color: #dc2626;
  font-weight: 600;
}
.error-msg {
  color: #dc2626;
  padding: 16px;
}
.loading,
.empty {
  color: var(--text-muted);
  padding: 16px;
}
</style>
