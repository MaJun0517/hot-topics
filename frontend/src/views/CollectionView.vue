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
      <h3 class="block-title">飞书推送</h3>
      <div class="push-actions">
        <button class="push-btn" :disabled="pushing" @click="doPush('report')">
          {{ pushing && pushType === 'report' ? '推送中…' : '📊 推送速报' }}
        </button>
        <button class="push-btn" :disabled="pushing" @click="doPush('digest')">
          {{ pushing && pushType === 'digest' ? '推送中…' : '📰 推送要闻' }}
        </button>
        <span v-if="pushStatus" class="push-status" :class="pushOk ? 'ok' : 'err'">{{ pushStatus }}</span>
      </div>

      <table class="push-table">
        <thead>
          <tr><th>时间</th><th>类型</th><th>渠道</th><th>接收人</th><th>状态</th></tr>
        </thead>
        <tbody>
          <tr v-for="h in history" :key="h.id">
            <td>{{ fmtPushTime(h.created_at) }}</td>
            <td>{{ h.report_type === 'digest' ? '要闻' : '速报' }}</td>
            <td>{{ h.channel === 'card' ? '卡片' : '文本' }}</td>
            <td class="mono">{{ h.recipient || '—' }}</td>
            <td :class="h.status === 'success' ? 'st-ok' : 'st-err'">{{ h.status === 'success' ? '成功' : '失败' }}</td>
          </tr>
          <tr v-if="!history.length"><td colspan="5" class="push-empty">暂无推送记录</td></tr>
        </tbody>
      </table>
    </div>
  </div>
</template>

<script setup>
import { ref, onMounted } from 'vue'
import api from '../api'
import { pushFeishu, getPushHistory } from '../api'

const sources = ref([])
const loading = ref(false)
const error = ref('')

const history = ref([])
const pushing = ref(false)
const pushType = ref('')
const pushStatus = ref('')
const pushOk = ref(true)

onMounted(async () => {
  loadHistory()
  loading.value = true
  try {
    const data = await api.get('/collection-status/').then(r => r.data)
    sources.value = data.sources || []
  } catch (e) {
    error.value = '加载失败：' + (e.response?.data?.detail || e.message)
  } finally {
    loading.value = false
  }
})

async function loadHistory() {
  try {
    const d = await getPushHistory({ page_size: 10 })
    history.value = d.results || []
  } catch (_) { /* 历史加载失败不阻塞推送 */ }
}

async function doPush(type) {
  pushing.value = true
  pushType.value = type
  pushStatus.value = ''
  try {
    const r = await pushFeishu({ report_type: type, format: 'card' })
    pushOk.value = !!r.success
    pushStatus.value = r.success ? (r.message || '推送成功') : ('推送失败：' + (r.message || ''))
    await loadHistory()
  } catch (e) {
    pushOk.value = false
    pushStatus.value = '推送失败：' + (e.response?.data?.message || e.message)
  } finally {
    pushing.value = false
    pushType.value = ''
  }
}

function fmtPushTime(iso) {
  if (!iso) return '—'
  const d = new Date(iso)
  const p = n => String(n).padStart(2, '0')
  return `${p(d.getMonth() + 1)}-${p(d.getDate())} ${p(d.getHours())}:${p(d.getMinutes())}`
}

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
.push-actions {
  display: flex;
  gap: 10px;
  align-items: center;
  margin-bottom: 14px;
}
.push-btn {
  padding: 6px 14px;
  border: none;
  border-radius: 8px;
  background: var(--color-accent);
  color: #fff;
  font-size: 13px;
  cursor: pointer;
}
.push-btn:disabled {
  opacity: 0.5;
  cursor: not-allowed;
}
.push-status {
  font-size: 13px;
}
.push-status.ok {
  color: var(--color-success);
}
.push-status.err {
  color: var(--color-error);
}
.push-table {
  width: 100%;
  border-collapse: collapse;
  font-size: 13px;
}
.push-table th,
.push-table td {
  text-align: left;
  padding: 7px 10px;
  border-bottom: 1px solid var(--border-color);
}
.push-table th {
  color: var(--text-muted);
  font-weight: 500;
}
.push-table .mono {
  font-family: ui-monospace, SFMono-Regular, monospace;
  font-size: 12px;
}
.push-table .st-ok {
  color: var(--color-success);
}
.push-table .st-err {
  color: var(--color-error);
}
.push-empty {
  text-align: center;
  color: var(--text-muted);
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
