<template>
  <div class="tool-card" :class="statusClass">
    <div class="tool-head">
      <span class="tool-badge">🔧 {{ tool.toolName }}</span>
      <span v-if="tool.latencyMs != null" class="tool-meta">{{ tool.latencyMs }}ms</span>
      <span class="tool-meta tool-status" :class="tool.status">{{ statusText }}</span>
    </div>
    <div v-if="hasArgs" class="tool-block">
      <div class="tool-label">参数</div>
      <pre class="tool-json">{{ argsText }}</pre>
    </div>
    <div v-if="hasResult" class="tool-block">
      <div class="tool-label">结果</div>
      <pre class="tool-json">{{ resultText }}</pre>
    </div>
  </div>
</template>

<script setup>
import { computed } from 'vue'

const props = defineProps({
  tool: { type: Object, required: true },
})

const statusClass = computed(() => (props.tool.status === 'error' ? 'is-error' : ''))
const statusText = computed(() => (props.tool.status === 'error' ? '❌ 失败' : '✅ 成功'))
const hasArgs = computed(() => {
  const a = props.tool.arguments
  return !!a && Object.keys(a).length > 0
})
const hasResult = computed(() => props.tool.result != null)

const argsText = computed(() => safeJson(props.tool.arguments, '{}'))
const resultText = computed(() => safeJson(props.tool.result, ''))

function safeJson(v, fallback) {
  if (v === undefined || v === null) return fallback
  const s = JSON.stringify(v, null, 2)
  return s.length > 800 ? s.slice(0, 800) + '\n…（过长已截断）' : s
}
</script>

<style scoped>
.tool-card {
  border: 1px solid var(--border-node);
  border-radius: 10px;
  background: var(--bg-card);
  padding: 10px 14px;
  max-width: 640px;
}
.tool-card.is-error {
  border-color: var(--color-error);
}
.tool-head {
  display: flex;
  align-items: center;
  gap: 10px;
  margin-bottom: 6px;
}
.tool-badge {
  font-weight: 600;
  font-size: 13px;
  color: var(--text-primary);
}
.tool-meta {
  font-size: 12px;
  color: var(--text-muted);
}
.tool-status {
  margin-left: auto;
}
.tool-status.error {
  color: var(--color-error);
}
.tool-status.success {
  color: var(--color-success);
}
.tool-block {
  margin-top: 6px;
}
.tool-label {
  font-size: 11px;
  color: var(--text-muted);
  margin-bottom: 3px;
}
.tool-json {
  font-size: 12px;
  line-height: 1.5;
  color: var(--text-secondary);
  background: var(--bg-primary);
  border-radius: 6px;
  padding: 6px 8px;
  overflow-x: auto;
  white-space: pre-wrap;
  word-break: break-all;
  margin: 0;
  max-height: 200px;
  overflow-y: auto;
}
</style>
