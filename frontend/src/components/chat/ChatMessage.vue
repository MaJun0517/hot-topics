<template>
  <div class="chat-msg" :class="msg.type">
    <template v-if="msg.type === 'user'">
      <div class="bubble user">{{ msg.content }}</div>
    </template>

    <template v-else-if="msg.type === 'assistant'">
      <div class="bubble assistant">
        <div v-if="msg.content" class="md" v-html="rendered"></div>
        <div v-else class="typing">…</div>
      </div>
    </template>

    <ToolResultCard v-else-if="msg.type === 'tool'" :tool="msg" />
    <ChartCard v-else-if="msg.type === 'chart'" :chart="msg.chart" />
    <ReportCard v-else-if="msg.type === 'report'" :report="msg.report" />
    <ApprovalCard
      v-else-if="msg.type === 'approval'"
      :approval="msg.approval"
      :busy="msg.busy"
      @resolve="(approve) => $emit('resolve-approval', msg.approval, approve)"
    />
  </div>
</template>

<script setup>
import { computed } from 'vue'
import { marked } from 'marked'
import ToolResultCard from './ToolResultCard.vue'
import ChartCard from './ChartCard.vue'
import ReportCard from './ReportCard.vue'
import ApprovalCard from './ApprovalCard.vue'

const props = defineProps({
  msg: { type: Object, required: true },
})

defineEmits(['resolve-approval'])

const rendered = computed(() => {
  try {
    return marked.parse(props.msg.content || '')
  } catch (_) {
    return props.msg.content || ''
  }
})
</script>

<style scoped>
.chat-msg {
  display: flex;
  margin: 10px 0;
}
.chat-msg.user {
  justify-content: flex-end;
}
.chat-msg.assistant {
  justify-content: flex-start;
}
.bubble {
  max-width: 640px;
  padding: 10px 14px;
  border-radius: 14px;
  font-size: 14px;
  line-height: 1.6;
  white-space: pre-wrap;
  word-break: break-word;
}
.bubble.user {
  background: var(--color-accent);
  color: #fff;
  border-bottom-right-radius: 4px;
}
.bubble.assistant {
  background: var(--bg-card);
  border: 1px solid var(--border-color);
  color: var(--text-primary);
  border-bottom-left-radius: 4px;
}
.typing {
  color: var(--text-muted);
}
/* markdown 样式（作用于 v-html 内容） */
.md :deep(table) {
  border-collapse: collapse;
  margin: 6px 0;
  font-size: 13px;
}
.md :deep(th),
.md :deep(td) {
  border: 1px solid var(--border-color);
  padding: 4px 8px;
  text-align: left;
}
.md :deep(th) {
  background: var(--bg-primary);
}
.md :deep(code) {
  background: var(--bg-primary);
  padding: 1px 5px;
  border-radius: 4px;
  font-size: 12px;
}
.md :deep(pre) {
  background: var(--bg-primary);
  padding: 8px;
  border-radius: 6px;
  overflow-x: auto;
}
.md :deep(pre code) {
  background: none;
  padding: 0;
}
.md :deep(h1),
.md :deep(h2),
.md :deep(h3) {
  margin: 8px 0 4px;
}
</style>
