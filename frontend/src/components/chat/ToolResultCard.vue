<template>
  <div class="tool-card" :class="statusClass">
    <div class="tool-head">
      <button class="tool-badge" title="点击折叠/展开" @click="open = !open">
        <span class="caret" :class="{ open }">▸</span>
        🔧 {{ tool.toolName }}
      </button>
      <span v-if="tool.latencyMs != null" class="tool-meta">{{ fmtMs(tool.latencyMs) }}</span>
      <span class="tool-meta tool-status" :class="tool.status">{{ statusText }}</span>
    </div>

    <template v-if="open">
      <!-- 失败：只展示错误，不铺大段 JSON -->
      <div v-if="isError" class="tool-error">{{ errorMessage || '工具执行失败' }}</div>

      <template v-else>
        <div v-if="hasArgs" class="tool-block">
          <button class="tool-label toggle" @click="showArgs = !showArgs">
            <span class="caret" :class="{ open: showArgs }">▸</span>
            <span>参数</span>
            <span v-if="!showArgs" class="args-hint">{{ argsHint }}</span>
          </button>
          <pre v-if="showArgs" class="tool-json">{{ argsText }}</pre>
        </div>

        <div v-if="hasResult" class="tool-block">
          <ToolResultView :tool-name="tool.toolName" :result="parsedResult" />
        </div>
      </template>
    </template>
  </div>
</template>

<script setup>
import { computed, ref } from 'vue'
import ToolResultView from './ToolResultView.vue'

const props = defineProps({
  tool: { type: Object, required: true },
})

const open = ref(false) // 简略：默认只显示工具名+状态，使用者无需看详情，点开才展开
const showArgs = ref(false) // 参数默认折叠

const isError = computed(() => props.tool.status === 'error')
const statusClass = computed(() => (isError.value ? 'is-error' : ''))
const statusText = computed(() => (isError.value ? '❌ 失败' : '✅ 成功'))

const errorMessage = computed(() => {
  const r = props.tool.result
  if (typeof r === 'string') {
    try { return JSON.parse(r)?.error || r } catch (_) { return r }
  }
  return r?.error || r?.message || ''
})

// result 兼容 live 对象与 DB 重放字符串（后端截断后的 JSON 文本）
const parsedResult = computed(() => {
  const r = props.tool.result
  if (typeof r === 'string') {
    try { return JSON.parse(r) } catch (_) { return r }
  }
  return r
})

const hasArgs = computed(() => {
  const a = props.tool.arguments
  return !!a && Object.keys(a).length > 0
})
const hasResult = computed(() => props.tool.result != null && props.tool.result !== '')

const argsHint = computed(() => {
  const a = props.tool.arguments
  if (!a) return ''
  const entries = Object.entries(a).filter(([k]) => !k.startsWith('_'))
  if (!entries.length) return ''
  const parts = entries.slice(0, 3).map(([k, v]) => `${k}=${typeof v === 'object' ? JSON.stringify(v) : v}`)
  return parts.join(' · ')
})

const argsText = computed(() => safeJson(props.tool.arguments, '{}'))

function fmtMs(ms) {
  if (ms == null) return ''
  return ms >= 1000 ? `${(ms / 1000).toFixed(1)}s` : `${ms}ms`
}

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
  padding: 8px 14px;
  max-width: 720px;
}
.tool-card.is-error {
  border-color: var(--color-error);
}
.tool-head {
  display: flex;
  align-items: center;
  gap: 10px;
  min-height: 22px;
}
.tool-badge {
  display: inline-flex;
  align-items: center;
  gap: 5px;
  border: none;
  background: none;
  cursor: pointer;
  font-weight: 600;
  font-size: 13px;
  color: var(--text-primary);
  padding: 2px 0;
  font-family: inherit;
}
.caret {
  display: inline-block;
  font-size: 10px;
  color: var(--text-muted);
  transition: transform 0.15s;
}
.caret.open {
  transform: rotate(90deg);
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
.tool-error {
  margin-top: 8px;
  font-size: 12.5px;
  color: var(--color-error);
  background: var(--color-error-bg);
  border-radius: 6px;
  padding: 6px 10px;
  word-break: break-all;
}
.tool-block {
  margin-top: 8px;
}
.tool-label {
  display: inline-flex;
  align-items: center;
  gap: 5px;
  font-size: 11px;
  color: var(--text-muted);
  margin-bottom: 4px;
  border: none;
  background: none;
  cursor: pointer;
  padding: 2px 0;
  font-family: inherit;
}
.args-hint {
  color: var(--text-muted);
  opacity: 0.8;
  max-width: 300px;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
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
