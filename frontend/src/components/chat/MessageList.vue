<template>
  <div class="message-list">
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
import { watch, nextTick } from 'vue'
import ChatMessage from './ChatMessage.vue'

const props = defineProps({
  messages: { type: Array, default: () => [] },
  conversationId: { type: Number, default: null },
})

const emit = defineEmits(['resolve-approval'])

// 用整页滚动（主页滚动条），不设内部滚动容器：新消息 / assistant 文本变化 /
// 切换会话时滚到页底。图表等异步渲染会推高页面，延迟重试几次确保落在底部。
function scrollToBottom() {
  nextTick().then(() => {
    window.scrollTo(0, document.documentElement.scrollHeight)
    setTimeout(() => window.scrollTo(0, document.documentElement.scrollHeight), 150)
    setTimeout(() => window.scrollTo(0, document.documentElement.scrollHeight), 500)
  })
}

watch(() => props.messages.length, scrollToBottom)
watch(() => props.messages[props.messages.length - 1]?.content, scrollToBottom)
// 切换会话时回到新会话底部
watch(() => props.conversationId, scrollToBottom)
</script>

<style scoped>
.message-list {
  padding: 16px;
}
.empty-hint {
  text-align: center;
  color: var(--text-muted);
  font-size: 13px;
  margin-top: 60px;
}
</style>
