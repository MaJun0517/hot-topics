<template>
  <aside class="details-panel" :class="{ open: visible }">
    <div class="details-head">
      <h3>详情</h3>
      <button class="icon-btn" title="关闭详情" @click="$emit('close')">
        <svg width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M6 6l12 12M18 6L6 18"/></svg>
      </button>
    </div>
    <div class="details-scroll">
      <div class="details-section">
        <h4>会话</h4>
        <div class="kv"><span class="k">标题</span><span class="v" :title="conversation?.title">{{ conversation?.title || '—' }}</span></div>
        <div class="kv"><span class="k">模型</span><span class="v">{{ conversation?.model === 'reason' ? 'DeepSeek-V4-Pro' : 'DeepSeek-V4-Flash' }}</span></div>
        <div class="kv"><span class="k">创建时间</span><span class="v">{{ fmtDate(conversation?.created_at) }}</span></div>
      </div>

      <div class="details-section">
        <h4>用量</h4>
        <template v-if="usage?.totals">
          <div class="kv"><span class="k">合计 tokens</span><span class="v">{{ fmtTokens(usage.totals.total_tokens) }}</span></div>
          <div class="kv"><span class="k">输入</span><span class="v">{{ fmtTokens(usage.totals.input_tokens) }}</span></div>
          <div class="kv"><span class="k">输出</span><span class="v">{{ fmtTokens(usage.totals.output_tokens) }}</span></div>
          <div v-if="usage.totals.cache_read_tokens" class="kv"><span class="k">缓存读取</span><span class="v">{{ fmtTokens(usage.totals.cache_read_tokens) }}</span></div>
        </template>
        <div v-if="usage?.by_day?.length" class="usage-days">
          <div v-for="d in usage.by_day.slice(-7)" :key="d.date" class="usage-day">
            <span class="usage-day-label">{{ d.date.slice(5) }}</span>
            <div class="usage-day-bar"><div class="usage-day-fill" :style="{ width: dayPct(d.total) }"></div></div>
            <span class="usage-day-val">{{ fmtTokens(d.total) }}</span>
          </div>
        </div>
        <div v-if="!usage?.totals && !usage?.by_day?.length" class="panel-empty">暂无用量数据</div>
      </div>

      <div class="details-section">
        <h4>编排日志</h4>
        <div class="event-log">
          <div v-for="ev in events" :key="ev.seq" class="ev" :class="{ hl: ev.highlight }">
            <span class="seq">#{{ ev.seq }}</span>
            <span class="t">{{ ev.type }}</span>
            <span class="d" :title="ev.detail">{{ ev.detail }}</span>
          </div>
          <div v-if="!events.length" class="panel-empty">发送消息后这里会展示 turn/step/tool 编排轨迹</div>
        </div>
      </div>
    </div>
  </aside>
</template>

<script setup>
// 详情栏：会话信息 + 用量 + 编排日志（实时收集 SSE 事件）
import { computed } from 'vue'

const props = defineProps({
  visible: { type: Boolean, default: false },
  conversation: { type: Object, default: null },
  usage: { type: Object, default: null },
  events: { type: Array, default: () => [] },
})

defineEmits(['close'])

function fmtTokens(n) {
  if (n == null) return '0'
  return n >= 1000 ? `${(n / 1000).toFixed(1)}k` : String(n)
}
function fmtDate(s) {
  if (!s) return '—'
  const d = new Date(s)
  return `${d.getMonth() + 1}-${d.getDate()} ${String(d.getHours()).padStart(2, '0')}:${String(d.getMinutes()).padStart(2, '0')}`
}
const dayPct = computed(() => {
  const byDay = props.usage?.by_day || []
  const max = Math.max(...byDay.map(d => d.total || 0), 1)
  return (total) => Math.max(2, Math.round(((total || 0) / max) * 100)) + '%'
})
</script>

<style scoped>
.details-panel {
  display: flex;
  flex-direction: column;
  height: 100%;
  background: var(--bg-sidebar);
  border-left: 1px solid var(--border-node);
  overflow: hidden;
}
.details-head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  padding: 12px 16px;
  border-bottom: 1px solid var(--border-node);
}
.details-head h3 {
  font-size: 14px;
  font-weight: 600;
  color: var(--text-primary);
}
.icon-btn {
  width: 28px;
  height: 28px;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  border-radius: 8px;
  color: var(--text-muted);
  transition: all 0.15s;
}
.icon-btn:hover {
  background: var(--bg-node-hover);
  color: var(--text-primary);
}
.details-scroll {
  flex: 1;
  overflow-y: auto;
  padding: 14px 16px;
}
.details-section {
  margin-bottom: 20px;
}
.details-section h4 {
  font-size: 11px;
  font-weight: 600;
  color: var(--text-muted);
  text-transform: uppercase;
  letter-spacing: 0.5px;
  margin-bottom: 8px;
}
.kv {
  display: flex;
  justify-content: space-between;
  gap: 10px;
  font-size: 13px;
  padding: 3px 0;
}
.kv .k {
  color: var(--text-secondary);
  flex: none;
}
.kv .v {
  color: var(--text-primary);
  font-weight: 500;
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}
.usage-days {
  display: flex;
  flex-direction: column;
  gap: 6px;
  margin-top: 10px;
}
.usage-day {
  display: flex;
  align-items: center;
  gap: 8px;
  font-size: 11px;
}
.usage-day-label {
  color: var(--text-muted);
  width: 30px;
  flex: none;
}
.usage-day-bar {
  flex: 1;
  height: 8px;
  border-radius: 4px;
  background: var(--bg-node-hover);
  overflow: hidden;
}
.usage-day-fill {
  height: 100%;
  border-radius: 4px;
  background: var(--color-ai);
  transition: width 0.3s ease;
}
.usage-day-val {
  color: var(--text-muted);
  width: 42px;
  text-align: right;
  flex: none;
}
.panel-empty {
  font-size: 12px;
  color: var(--text-muted);
  padding: 8px 0;
}
.event-log {
  display: flex;
  flex-direction: column;
  gap: 2px;
  font-family: ui-monospace, 'SF Mono', Consolas, monospace;
  font-size: 11.5px;
}
.event-log .ev {
  display: flex;
  gap: 8px;
  padding: 2px 0;
  color: var(--text-secondary);
}
.event-log .ev .seq {
  color: var(--text-muted);
  flex: none;
}
.event-log .ev .t {
  color: var(--color-accent);
  flex: none;
}
.event-log .ev .d {
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}
.event-log .ev.hl {
  background: var(--bubble-user-bg);
  border-radius: 4px;
  padding: 2px 4px;
}
</style>
