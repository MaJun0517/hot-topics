<template>
  <div class="chat-msg" :class="msg.type">
    <template v-if="msg.type === 'user'">
      <div class="user-stack">
        <div class="bubble user">{{ msg.content }}</div>
        <span v-if="msg.time" class="user-time">{{ msg.time }}</span>
      </div>
    </template>

    <template v-else-if="msg.type === 'assistant'">
      <div class="assistant-node">
        <TypewriterText
          v-if="msg.content"
          :text="msg.content"
          :animate="!!msg.streaming"
          @tick="$emit('tick')"
        >
          <template #default="{ visible }">
            <div class="md" v-html="renderMd(visible)"></div>
          </template>
        </TypewriterText>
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
    <DeepDivingStatus v-else-if="msg.type === 'deep-diving'" :started-at="msg.startedAt" />
    <StatsLine v-else-if="msg.type === 'stats'" :stats="msg.stats" />
    <TurnTail
      v-else-if="msg.type === 'turn-tail'"
      :content="msg.content"
      @regenerate="$emit('regenerate')"
    />
  </div>
</template>

<script setup>
import { marked } from 'marked'
import TypewriterText from './TypewriterText.vue'
import ToolResultCard from './ToolResultCard.vue'
import ChartCard from './ChartCard.vue'
import ReportCard from './ReportCard.vue'
import ApprovalCard from './ApprovalCard.vue'
import DeepDivingStatus from './DeepDivingStatus.vue'
import StatsLine from './StatsLine.vue'
import TurnTail from './TurnTail.vue'

const props = defineProps({
  msg: { type: Object, required: true },
})

defineEmits(['resolve-approval', 'regenerate', 'tick'])

function renderMd(text) {
  try {
    return marked.parse(text || '')
  } catch (_) {
    return text || ''
  }
}
</script>

<style scoped>
.chat-msg {
  display: flex;
  margin: 4px 0;
}
.chat-msg.user {
  justify-content: flex-end;
}
.chat-msg.assistant,
.chat-msg.deep-diving,
.chat-msg.stats,
.chat-msg.turn-tail,
.chat-msg.tool,
.chat-msg.chart,
.chat-msg.report,
.chat-msg.approval {
  justify-content: flex-start;
}
.user-stack {
  display: flex;
  flex-direction: column;
  align-items: flex-end;
  gap: 3px;
  max-width: 88%;
}
.bubble.user {
  padding: 9px 14px;
  border-radius: 18px;
  border-bottom-right-radius: 6px;
  background: var(--bubble-user-bg);
  color: var(--bubble-user-text);
  font-size: 14px;
  line-height: 1.6;
  white-space: pre-wrap;
  word-break: break-word;
}
.user-time {
  font-size: 11px;
  color: var(--text-muted);
  padding-right: 4px;
}
.assistant-node {
  max-width: 100%;
  width: 100%;
}
.md {
  font-size: 14px;
  line-height: 1.7;
  color: var(--text-primary);
}
.md :deep(p) {
  margin: 8px 0;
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
  border: 1px solid var(--border-node);
  padding: 4px 8px;
  text-align: left;
}
.md :deep(th) {
  background: var(--md-code-bg);
}
.md :deep(code) {
  background: var(--md-code-bg);
  padding: 1px 5px;
  border-radius: 5px;
  font-size: 12.5px;
  font-family: ui-monospace, 'SF Mono', Consolas, monospace;
}
.md :deep(pre) {
  background: var(--md-code-bg);
  padding: 10px 12px;
  border-radius: 10px;
  border: 1px solid var(--border-node);
  overflow-x: auto;
  font-size: 12.5px;
}
.md :deep(pre code) {
  background: none;
  padding: 0;
}
.md :deep(h1),
.md :deep(h2),
.md :deep(h3),
.md :deep(h4) {
  margin: 14px 0 6px;
  font-weight: 600;
  color: var(--text-primary);
}
.md :deep(ul),
.md :deep(ol) {
  margin: 6px 0;
  padding-left: 22px;
}
.md :deep(li) {
  margin: 2px 0;
}
.md :deep(blockquote) {
  margin: 8px 0;
  padding: 2px 12px;
  border-left: 3px solid var(--border-node);
  color: var(--text-secondary);
}
.md :deep(a) {
  color: var(--color-accent);
  text-decoration: none;
}
.md :deep(strong) {
  font-weight: 600;
}
</style>
