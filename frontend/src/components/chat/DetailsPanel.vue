<template>
  <aside class="details-panel" :class="{ open: visible }">
    <div class="details-head">
      <h3>详情</h3>
      <button class="icon-btn" title="关闭详情" @click="$emit('close')">
        <svg width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M6 6l12 12M18 6L6 18"/></svg>
      </button>
    </div>

    <div class="details-scroll">
      <!-- 会话信息卡 -->
      <div class="details-section">
        <h4>会话</h4>
        <div class="session-card">
          <div class="s-title" :title="conversation?.title">{{ conversation?.title || '—' }}</div>
          <div class="s-meta">
            <span class="model-pill">{{ modelName }}</span>
            <span class="s-time">创建于 {{ fmtDate(conversation?.created_at) }}</span>
          </div>
        </div>
      </div>

      <!-- 用量：统计瓷砖 + 每日柱状图 -->
      <div class="details-section">
        <h4>用量</h4>
        <template v-if="usage?.totals">
          <div class="usage-grid">
            <div class="usage-tile">
              <span class="ut-label">合计</span>
              <span class="ut-value">{{ fmtTokens(usage.totals.total_tokens) }}</span>
            </div>
            <div class="usage-tile">
              <span class="ut-label">输入</span>
              <span class="ut-value">{{ fmtTokens(usage.totals.input_tokens) }}</span>
            </div>
            <div class="usage-tile">
              <span class="ut-label">输出</span>
              <span class="ut-value">{{ fmtTokens(usage.totals.output_tokens) }}</span>
            </div>
            <div class="usage-tile" :class="{ 'is-zero': !cacheHitRate }">
              <span class="ut-label">缓存命中</span>
              <span class="ut-value">{{ cacheHitRate || '—' }}</span>
            </div>
          </div>
          <!-- 上下文窗口占用 -->
          <div v-if="context" class="context-row">
            <div class="ctx-head">
              <span class="ctx-label">上下文窗口</span>
              <span class="ctx-val">{{ fmtTokens(context.used_tokens) }} / {{ fmtTokens(context.window) }}</span>
            </div>
            <div class="ctx-bar">
              <div class="ctx-fill" :class="ctxTone" :style="{ width: ctxPct + '%' }"></div>
            </div>
            <div class="ctx-pct">{{ context.used_pct }}% 已占用</div>
          </div>
          <div class="cost-row">
            <span class="cost-label">累计费用</span>
            <span class="cost-value">¥{{ costText }}</span>
          </div>
          <div v-if="usage.by_day?.length" class="usage-chart">
            <BaseChart :option="chartOption" height="120px" />
            <div class="usage-chart-caption">近 7 天 tokens</div>
          </div>
        </template>
        <div v-if="!usage?.totals" class="panel-empty">暂无用量数据</div>
      </div>

      <!-- 编排日志 -->
      <div class="details-section">
        <h4>编排日志</h4>
        <div class="event-log">
          <div v-for="ev in events" :key="ev.seq" class="ev">
            <span class="ev-dot" :class="typeClass(ev.type)"></span>
            <span class="t">{{ shortType(ev.type) }}</span>
            <span class="d" :title="ev.detail">{{ ev.detail }}</span>
          </div>
          <div v-if="!events.length" class="panel-empty">发送消息后这里会展示 turn/step/tool 编排轨迹</div>
        </div>
      </div>
    </div>
  </aside>
</template>

<script setup>
import { computed } from 'vue'
import BaseChart from '../charts/BaseChart.vue'

const props = defineProps({
  visible: { type: Boolean, default: false },
  conversation: { type: Object, default: null },
  usage: { type: Object, default: null },
  context: { type: Object, default: null },
  events: { type: Array, default: () => [] },
})

defineEmits(['close'])

const modelName = computed(() =>
  props.conversation?.model === 'reason' ? 'DeepSeek-V4-Pro' : 'DeepSeek-V4-Flash')

// 缓存命中率：缓存读取 ÷ (缓存 + 正常输入) × 100%
const cacheHitRate = computed(() => {
  const t = props.usage?.totals
  if (!t) return null
  const cache = t.cache_read_tokens || 0
  const input = t.input_tokens || 0
  const total = cache + input
  if (total <= 0) return null
  return Math.round((cache / total) * 100) + '%'
})

// 累计费用（后端按模型档位单价计算，返回 CNY）
const costText = computed(() => {
  const c = props.usage?.cost
  if (c == null) return '—'
  return c < 0.01 ? c.toFixed(4) : c.toFixed(2)
})

// 上下文窗口占用：进度条 + 阈值变色（<60% 绿 / 60-85% 橙 / >85% 红）
const ctxPct = computed(() => {
  const p = props.context?.used_pct
  if (p == null) return 0
  return Math.min(Math.round(p), 100)
})
const ctxTone = computed(() => {
  const p = props.context?.used_pct ?? 0
  if (p >= 85) return 'danger'
  if (p >= 60) return 'warn'
  return ''
})

function fmtTokens(n) {
  if (n == null) return '0'
  if (n >= 10000) return (n / 10000).toFixed(1) + '万'
  if (n >= 1000) return (n / 1000).toFixed(1) + 'k'
  return String(n)
}
function fmtDate(s) {
  if (!s) return '—'
  const d = new Date(s)
  if (isNaN(d.getTime())) return '—'
  return `${d.getMonth() + 1}-${d.getDate()} ${String(d.getHours()).padStart(2, '0')}:${String(d.getMinutes()).padStart(2, '0')}`
}

// 近 7 天用量柱状图
const chartOption = computed(() => {
  const days = (props.usage?.by_day || []).slice(-7)
  return {
    grid: { left: 6, right: 6, top: 18, bottom: 0, containLabel: true },
    xAxis: {
      type: 'category',
      data: days.map(d => d.date.slice(5)),
      axisLabel: { fontSize: 10 },
      axisLine: { show: false },
      axisTick: { show: false },
    },
    yAxis: { type: 'value', show: false },
    tooltip: {
      trigger: 'axis',
      valueFormatter: (v) => fmtTokens(v) + ' tokens',
    },
    series: [{
      type: 'bar',
      data: days.map(d => d.total),
      barWidth: '55%',
      itemStyle: { borderRadius: [4, 4, 0, 0] },
    }],
  }
})

// 编排日志：类型 → 颜色 / 短名
function typeClass(t) {
  if (t.includes('tool')) return 'tool'
  if (t.includes('approval')) return 'approval'
  if (t.includes('done')) return 'done'
  if (t.includes('error')) return 'error'
  return 'turn'
}
function shortType(t) {
  return t.replace('turn/', '回合').replace('approval.', '').replace('assistant_delta', 'step')
}
</script>

<style scoped>
.details-panel {
  display: flex;
  flex-direction: column;
  height: 100%;
  background: transparent;
  overflow: hidden;
}
.details-head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  padding: 12px 16px;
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
  padding: 6px 16px 20px;
}
.details-section {
  margin-bottom: 22px;
}
.details-section h4 {
  font-size: 11px;
  font-weight: 600;
  color: var(--text-muted);
  text-transform: uppercase;
  letter-spacing: 0.5px;
  margin-bottom: 10px;
}

/* ---- 会话信息卡 ---- */
.session-card {
  background: var(--bg-card);
  border: 1px solid var(--border-node);
  border-radius: 12px;
  padding: 12px 14px;
}
.s-title {
  font-size: 14px;
  font-weight: 600;
  color: var(--text-primary);
  line-height: 1.5;
  display: -webkit-box;
  -webkit-line-clamp: 2;
  -webkit-box-orient: vertical;
  overflow: hidden;
  word-break: break-all;
}
.s-meta {
  display: flex;
  align-items: center;
  gap: 8px;
  margin-top: 10px;
}
.model-pill {
  font-size: 11px;
  font-weight: 600;
  color: var(--color-accent);
  background: var(--bubble-user-bg);
  border: 1px solid var(--border-node);
  padding: 2px 10px;
  border-radius: 999px;
  white-space: nowrap;
}
.s-time {
  font-size: 11px;
  color: var(--text-muted);
}

/* ---- 用量统计瓷砖 ---- */
.usage-grid {
  display: grid;
  grid-template-columns: 1fr 1fr;
  gap: 8px;
}
.usage-tile {
  background: var(--bg-card);
  border: 1px solid var(--border-node);
  border-radius: 10px;
  padding: 10px 12px;
  display: flex;
  flex-direction: column;
  gap: 2px;
}
.usage-tile.is-zero {
  opacity: 0.55;
}
.ut-label {
  font-size: 11px;
  color: var(--text-muted);
}
.ut-value {
  font-size: 17px;
  font-weight: 700;
  color: var(--text-primary);
  font-variant-numeric: tabular-nums;
}
.context-row {
  margin-top: 8px;
  background: var(--bg-card);
  border: 1px solid var(--border-node);
  border-radius: 10px;
  padding: 9px 12px;
}
.ctx-head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  font-size: 11px;
}
.ctx-label {
  color: var(--text-muted);
}
.ctx-val {
  color: var(--text-secondary);
  font-variant-numeric: tabular-nums;
}
.ctx-bar {
  margin-top: 6px;
  height: 6px;
  border-radius: 3px;
  background: var(--bg-node-hover);
  overflow: hidden;
}
.ctx-fill {
  height: 100%;
  border-radius: 3px;
  background: var(--color-success);
  transition: width 0.3s ease;
}
.ctx-fill.warn {
  background: var(--color-warn);
}
.ctx-fill.danger {
  background: var(--color-error);
}
.ctx-pct {
  margin-top: 4px;
  font-size: 10.5px;
  color: var(--text-muted);
  text-align: right;
}
.cost-row {
  margin-top: 8px;
  display: flex;
  align-items: center;
  justify-content: space-between;
  background: var(--bg-card);
  border: 1px solid var(--border-node);
  border-radius: 10px;
  padding: 9px 12px;
}
.cost-label {
  font-size: 11px;
  color: var(--text-muted);
}
.cost-value {
  font-size: 15px;
  font-weight: 700;
  color: var(--color-accent);
  font-variant-numeric: tabular-nums;
}
.usage-chart {
  margin-top: 10px;
  background: var(--bg-card);
  border: 1px solid var(--border-node);
  border-radius: 10px;
  padding: 8px 10px 6px;
}
.usage-chart-caption {
  font-size: 10.5px;
  color: var(--text-muted);
  text-align: center;
  margin-top: 2px;
}

/* ---- 编排日志 ---- */
.event-log {
  display: flex;
  flex-direction: column;
  gap: 3px;
  font-family: ui-monospace, 'SF Mono', Consolas, monospace;
  font-size: 11.5px;
}
.ev {
  display: flex;
  align-items: center;
  gap: 7px;
  padding: 4px 6px;
  border-radius: 6px;
  background: var(--bg-card);
  border: 1px solid var(--border-node);
}
.ev-dot {
  flex: none;
  width: 7px;
  height: 7px;
  border-radius: 50%;
}
.ev-dot.turn { background: var(--color-accent); }
.ev-dot.tool { background: #a855f7; }
.ev-dot.approval { background: var(--color-warn); }
.ev-dot.done { background: var(--color-success); }
.ev-dot.error { background: var(--color-error); }
.ev .t {
  flex: none;
  color: var(--text-secondary);
}
.ev .d {
  flex: 1;
  min-width: 0;
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
  color: var(--text-muted);
}
.panel-empty {
  font-size: 12px;
  color: var(--text-muted);
  padding: 8px 0;
}
</style>
