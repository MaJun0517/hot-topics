<template>
  <div class="turn-tail">
    <button class="tail-btn" :class="{ copied }" @click="copy">
      <svg width="12" height="12" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><rect x="9" y="9" width="12" height="12" rx="2"/><path d="M5 15H4a2 2 0 0 1-2-2V4a2 2 0 0 1 2-2h9a2 2 0 0 1 2 2v1"/></svg>
      {{ copied ? '已复制 ✓' : '复制回答' }}
    </button>
    <button class="tail-btn" @click="$emit('regenerate')">
      <svg width="12" height="12" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M21 12a9 9 0 1 1-2.6-6.4M21 3v6h-6"/></svg>
      重新生成
    </button>
  </div>
</template>

<script setup>
// 回合尾部操作：复制最后一段 AI 回答 / 重新生成（重发最后一条 user 消息）
import { ref } from 'vue'

const props = defineProps({
  content: { type: String, default: '' },
})
defineEmits(['regenerate'])

const copied = ref(false)
let copyTimer = null

function copy() {
  navigator.clipboard?.writeText(props.content || '').catch(() => {})
  copied.value = true
  clearTimeout(copyTimer)
  copyTimer = setTimeout(() => { copied.value = false }, 1500)
}
</script>

<style scoped>
.turn-tail {
  display: flex;
  gap: 6px;
  padding: 8px 2px;
}
.tail-btn {
  display: inline-flex;
  align-items: center;
  gap: 5px;
  font-size: 12px;
  font-weight: 500;
  color: var(--text-muted);
  padding: 4px 10px;
  border-radius: 8px;
  border: 1px solid var(--border-node);
  background: var(--bg-card);
  transition: all 0.15s;
}
.tail-btn:hover {
  color: var(--text-primary);
  background: var(--bg-node-hover);
}
.tail-btn.copied {
  color: var(--color-success);
  border-color: var(--color-success);
}
</style>
