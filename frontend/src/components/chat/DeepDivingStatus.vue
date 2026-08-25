<template>
  <div class="deep-diving" role="status">
    <span class="spinner"></span>
    <span>Deep diving<span class="dots"><span></span><span></span><span></span></span></span>
    <span v-if="elapsed >= 4" class="clock">· {{ elapsed }}s</span>
  </div>
</template>

<script setup>
// 深潜状态节点：流式期间显示，4s 后出现运行秒表（对齐 dsh ChatView TurnStatus）
import { ref, onMounted, onBeforeUnmount } from 'vue'

const props = defineProps({
  startedAt: { type: Number, default: () => Date.now() },
})

const elapsed = ref(0)
let timer = null

onMounted(() => {
  timer = setInterval(() => {
    elapsed.value = Math.floor((Date.now() - props.startedAt) / 1000)
  }, 500)
})
onBeforeUnmount(() => clearInterval(timer))
</script>

<style scoped>
.deep-diving {
  display: flex;
  align-items: center;
  gap: 8px;
  padding: 12px 2px;
  font-size: 13px;
  color: var(--text-muted);
}
.spinner {
  width: 13px;
  height: 13px;
  border-radius: 50%;
  border: 2px solid var(--border-color);
  border-top-color: var(--color-accent);
  animation: spin 0.8s linear infinite;
}
@keyframes spin {
  to { transform: rotate(360deg); }
}
.clock {
  font-variant-numeric: tabular-nums;
  color: var(--text-muted);
}
.dots span {
  display: inline-block;
  width: 3px;
  height: 3px;
  border-radius: 50%;
  margin: 0 1px;
  background: var(--text-muted);
  animation: dots 1.4s infinite;
}
.dots span:nth-child(2) { animation-delay: 0.2s; }
.dots span:nth-child(3) { animation-delay: 0.4s; }
@keyframes dots {
  0%, 60%, 100% { opacity: 0.3; }
  30% { opacity: 1; }
}
</style>
