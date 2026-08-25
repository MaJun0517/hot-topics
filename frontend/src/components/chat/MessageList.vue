<template>
  <div ref="scrollEl" class="message-list">
    <div v-if="messages.length === 0" class="empty-hint">
      向 AI 助手提问热点问题，例如「今天微博最热的话题是什么？」
    </div>
    <ChatMessage
      v-for="(m, i) in messages"
      :key="m.id || i"
      :msg="m"
      @resolve-approval="(approval, approve) => $emit('resolve-approval', approval, approve)"
    />
  </div>
</template>

<script setup>
import { ref, watch, nextTick } from 'vue'
import ChatMessage from './ChatMessage.vue'

const props = defineProps({
  messages: { type: Array, default: () => [] },
})

const emit = defineEmits(['resolve-approval'])

const scrollEl = ref(null)

watch(
  () => props.messages.length,
  async () => {
    await nextTick()
    if (scrollEl.value) scrollEl.value.scrollTop = scrollEl.value.scrollHeight
  },
  { immediate: true }
)
</script>

<style scoped>
.message-list {
  flex: 1;
  overflow-y: auto;
  padding: 16px;
}
.empty-hint {
  text-align: center;
  color: var(--text-muted);
  font-size: 13px;
  margin-top: 60px;
}
</style>
