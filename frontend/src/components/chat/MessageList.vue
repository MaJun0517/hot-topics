<template>
  <div class="chat-scroll" ref="scrollEl">
    <div class="chat-column">
      <ChatMessage
        v-for="(m, i) in messages"
        :key="m.key || m.id || i"
        :msg="m"
        @resolve-approval="(approval, approve) => $emit('resolve-approval', approval, approve)"
        @regenerate="$emit('regenerate')"
        @tick="scrollToBottom"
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

function forceScrollBottom() {
  // 无条件滚到底部（发送消息后）
  nextTick(() => {
    const el = scrollEl.value
    if (el) el.scrollTop = el.scrollHeight
    atBottom.value = true
  })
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

let lastUserKey = null // 记住最近一条用户消息的 key，用于识别「新发送」
watch(() => props.messages.length, () => {
  const msgs = props.messages
  // 从尾部找最后一条 user 消息（末尾可能是 deep-diving/assistant 等紧随节点）
  let userMsg = null
  for (let i = msgs.length - 1; i >= 0; i--) {
    if (msgs[i].type === 'user') { userMsg = msgs[i]; break }
  }
  const k = userMsg ? (userMsg.key || userMsg.id) : null
  if (k && k !== lastUserKey) {
    lastUserKey = k
    forceScrollBottom() // 发送消息后强制滚到底部，不受此前滚动位置影响
  } else {
    scrollToBottom()
  }
})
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
  /* 去掉平滑滚动：打字机高频 tick 跟随需即时定位，平滑会滞后导致跟随中断 */
}
.chat-column {
  max-width: 1240px; /* 加宽：填满对话卡，减少左右空白 */
  margin: 0 auto;
  /* 底部留白让最后一条消息可滚到悬浮输入框上方 */
  padding: 16px 28px 170px;
  display: flex;
  flex-direction: column;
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
