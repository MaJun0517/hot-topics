<template>
  <div class="chat-scroll" ref="scrollEl">
    <div class="chat-column">
      <div v-if="messages.length === 0" class="empty-hint">
        向 AI 助手提问热点问题，例如「今天微博最热的话题是什么？」
      </div>
      <ChatMessage
        v-for="(m, i) in messages"
        :key="m.key || m.id || i"
        :msg="m"
        @resolve-approval="(approval, approve) => $emit('resolve-approval', approval, approve)"
        @regenerate="$emit('regenerate')"
      />
      <div v-if="!atBottom" class="to-bottom-wrap">
        <button class="to-bottom" title="回到底部" @click="toBottom">
          <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.4"><path d="M6 9l6 6 6-6"/></svg>
        </button>
      </div>
    </div>
  </div>
</template>

<script setup>
import { ref, watch, nextTick, onMounted, onBeforeUnmount } from 'vue'
import ChatMessage from './ChatMessage.vue'

const props = defineProps({
  messages: { type: Array, default: () => [] },
  conversationId: { type: Number, default: null },
})

const emit = defineEmits(['resolve-approval', 'regenerate'])

const scrollEl = ref(null)
const atBottom = ref(true)
const FOLLOW = 24

function isAtBottom() {
  const el = scrollEl.value
  if (!el) return true
  return el.scrollHeight - el.scrollTop - el.clientHeight <= FOLLOW
}

function toBottom() {
  const el = scrollEl.value
  if (!el) return
  el.scrollTop = el.scrollHeight
  atBottom.value = true
}

function onScroll() {
  atBottom.value = isAtBottom()
}

function scrollToBottom() {
  nextTick(() => {
    if (atBottom.value || isAtBottom()) {
      const el = scrollEl.value
      if (el) el.scrollTop = el.scrollHeight
    }
  })
}

watch(() => props.messages.length, scrollToBottom)
watch(() => props.messages[props.messages.length - 1]?.content, scrollToBottom)
watch(() => props.conversationId, () => {
  nextTick(() => {
    const el = scrollEl.value
    if (el) el.scrollTop = el.scrollHeight
    atBottom.value = true
  })
})

onMounted(() => {
  const el = scrollEl.value
  if (el) el.addEventListener('scroll', onScroll, { passive: true })
})
onBeforeUnmount(() => {
  const el = scrollEl.value
  if (el) el.removeEventListener('scroll', onScroll)
})
</script>

<style scoped>
.chat-scroll {
  flex: 1;
  min-height: 0;
  overflow-y: auto;
  scroll-behavior: smooth;
}
.chat-column {
  max-width: 900px;
  margin: 0 auto;
  padding: 16px 28px 24px;
  display: flex;
  flex-direction: column;
}
.empty-hint {
  text-align: center;
  color: var(--text-muted);
  font-size: 13px;
  margin-top: 60px;
}
.to-bottom-wrap {
  position: sticky;
  bottom: 0;
  height: 0;
  text-align: center;
}
.to-bottom {
  transform: translateY(-14px);
  width: 32px;
  height: 32px;
  border-radius: 50%;
  background: var(--bg-card);
  border: 1px solid var(--border-node);
  display: inline-flex;
  align-items: center;
  justify-content: center;
  color: var(--text-muted);
  box-shadow: 0 2px 8px rgba(0, 0, 0, 0.08);
  transition: all 0.15s;
}
.to-bottom:hover {
  color: var(--text-primary);
}
</style>
