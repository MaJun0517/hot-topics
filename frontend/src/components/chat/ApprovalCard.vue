<template>
  <div class="approval-card" :class="{ resolved: status !== 'pending' }">
    <div class="approval-title">🔐 需要你的确认</div>
    <div class="approval-body">
      <div class="approval-tool">{{ approval.toolName }}</div>
      <div v-if="description" class="approval-desc">{{ description }}</div>
      <pre v-if="hasArgs" class="approval-json">{{ argsText }}</pre>
    </div>
    <div class="approval-actions" v-if="status === 'pending'">
      <button class="btn-approve" :disabled="busy" @click="$emit('resolve', true)">✓ 批准</button>
      <button class="btn-reject" :disabled="busy" @click="$emit('resolve', false)">✕ 拒绝</button>
    </div>
    <div class="approval-result" v-else>
      {{ status === 'approved' ? '✅ 已批准' : '❌ 已拒绝' }}
    </div>
  </div>
</template>

<script setup>
import { computed } from 'vue'

const props = defineProps({
  approval: { type: Object, required: true },
  busy: { type: Boolean, default: false },
})

defineEmits(['resolve'])

const status = computed(() => props.approval?.status || 'pending')
const description = computed(() => props.approval?.description || '')
const hasArgs = computed(() => {
  const a = props.approval?.arguments
  return !!a && Object.keys(a).length > 0
})
const argsText = computed(() => JSON.stringify(props.approval?.arguments || {}, null, 2))
</script>

<style scoped>
.approval-card {
  border: 1px solid var(--color-warn);
  border-radius: 10px;
  background: var(--color-warn-bg);
  padding: 10px 14px;
  max-width: 560px;
}
.approval-card.resolved {
  border-color: var(--border-node);
  background: var(--bg-card);
}
.approval-title {
  font-weight: 600;
  font-size: 13px;
  color: var(--color-warn);
}
.approval-body {
  margin-top: 6px;
}
.approval-tool {
  font-size: 13px;
  font-weight: 600;
  color: var(--text-primary);
  font-family: monospace;
}
.approval-desc {
  font-size: 12px;
  color: var(--text-secondary);
  margin-top: 2px;
}
.approval-json {
  font-size: 12px;
  color: var(--text-secondary);
  background: var(--bg-card);
  border: 1px solid var(--border-node);
  border-radius: 6px;
  padding: 6px 8px;
  overflow-x: auto;
  margin: 6px 0 0;
  white-space: pre-wrap;
  word-break: break-all;
  max-height: 120px;
  overflow-y: auto;
}
.approval-actions {
  display: flex;
  gap: 8px;
  margin-top: 10px;
}
.btn-approve,
.btn-reject {
  border: none;
  font-size: 13px;
  padding: 6px 16px;
  border-radius: 14px;
  cursor: pointer;
  transition: opacity 0.2s;
}
.btn-approve {
  background: var(--color-accent);
  color: #fff;
}
.btn-reject {
  background: var(--color-error);
  color: #fff;
}
.btn-approve:hover:not(:disabled),
.btn-reject:hover:not(:disabled) {
  opacity: 0.85;
}
.btn-approve:disabled,
.btn-reject:disabled {
  opacity: 0.5;
  cursor: not-allowed;
}
.approval-result {
  margin-top: 8px;
  font-size: 13px;
  font-weight: 600;
  color: var(--text-secondary);
}
</style>
