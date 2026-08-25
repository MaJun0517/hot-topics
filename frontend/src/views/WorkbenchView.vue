<template>
  <div class="workbench">
    <ConversationSidebar
      :conversations="conversations"
      :current-id="currentConv?.id"
      :loading="loadingConvs"
      @select="selectConversation"
      @create="createConversation"
      @rename="renameConversation"
      @delete="deleteConversation"
    />
    <div class="chat-main">
      <div class="chat-head">
        <div class="head-title">
          {{ currentConv ? currentConv.title : 'AI 工作台' }}
          <span v-if="usage" class="usage">{{ usage.request_count }} 请求 · {{ fmtTokens(usage.total_tokens) }}</span>
        </div>
      </div>
      <MessageList
        :messages="messages"
        :conversation-id="currentConv?.id"
        @resolve-approval="resolveApproval"
      />
      <div v-if="errorMsg" class="error-banner">⚠ {{ errorMsg }}</div>
      <ChatInput :disabled="streaming" @send="sendMessage" />
    </div>
  </div>
</template>

<script setup>
import { ref, onMounted } from 'vue'
import ConversationSidebar from '../components/chat/ConversationSidebar.vue'
import MessageList from '../components/chat/MessageList.vue'
import ChatInput from '../components/chat/ChatInput.vue'
import {
  listConversations,
  createConversation as apiCreate,
  renameConversation as apiRename,
  deleteConversation as apiDelete,
  getMessages,
  getPendingApproval,
  getUsageSummary,
  streamChat,
  streamApprovalResolve,
} from '../api/ai'

const conversations = ref([])
const currentConv = ref(null)
const messages = ref([])
const streaming = ref(false)
const loadingConvs = ref(false)
const errorMsg = ref('')
const usage = ref(null)

let seq = 0
const nextId = () => `local_${++seq}`

function fmtTokens(n) {
  if (n == null) return ''
  return n >= 1000 ? `${(n / 1000).toFixed(1)}k tokens` : `${n} tokens`
}

// --------- 会话管理 ---------

async function loadConversations() {
  loadingConvs.value = true
  try {
    conversations.value = await listConversations()
  } catch (e) {
    errorMsg.value = '加载会话失败：' + (e.response?.data?.detail || e.message)
  } finally {
    loadingConvs.value = false
  }
}

async function selectConversation(c) {
  currentConv.value = c
  messages.value = []
  streaming.value = false
  errorMsg.value = ''
  try {
    const msgs = await getMessages(c.id)
    messages.value = msgs.map(mapDbMessage)
    const pending = await getPendingApproval(c.id)
    if (pending) {
      messages.value.push({
        type: 'approval',
        approval: { approvalId: pending.id, toolName: pending.tool_name, arguments: pending.arguments, description: pending.description, status: 'pending' },
        busy: false,
        id: nextId(),
      })
    }
  } catch (e) {
    errorMsg.value = '加载消息失败：' + (e.response?.data?.detail || e.message)
  }
}

function mapDbMessage(m) {
  if (m.role === 'user') return { type: 'user', content: m.content, id: m.id }
  if (m.role === 'assistant') return { type: 'assistant', content: m.content, id: m.id }
  if (m.role === 'tool') {
    return {
      type: 'tool',
      toolName: m.extra?.tool_name || 'tool',
      arguments: m.tool_results || {},
      result: m.content,
      status: 'success',
      id: m.id,
    }
  }
  return { type: 'assistant', content: m.content, id: m.id }
}

async function createConversation() {
  try {
    const c = await apiCreate('新对话')
    conversations.value.unshift(c)
    await selectConversation(c)
  } catch (e) {
    errorMsg.value = '新建会话失败：' + (e.response?.data?.detail || e.message)
  }
}

async function renameConversation(c, title) {
  try {
    const updated = await apiRename(c.id, title)
    const idx = conversations.value.findIndex(x => x.id === c.id)
    if (idx >= 0) conversations.value[idx] = updated
    if (currentConv.value?.id === c.id) currentConv.value = updated
  } catch (e) {
    errorMsg.value = '重命名失败：' + (e.response?.data?.detail || e.message)
  }
}

async function deleteConversation(c) {
  try {
    await apiDelete(c.id)
    conversations.value = conversations.value.filter(x => x.id !== c.id)
    if (currentConv.value?.id === c.id) {
      currentConv.value = null
      messages.value = []
    }
  } catch (e) {
    errorMsg.value = '删除失败：' + (e.response?.data?.detail || e.message)
  }
}

// --------- 用量 ---------

async function loadUsage() {
  try {
    usage.value = await getUsageSummary()
  } catch (_) { /* 用量加载失败不阻塞 */ }
}

// --------- 流式消息 ---------

function makeHandlers() {
  return {
    onDelta(delta) {
      const last = messages.value[messages.value.length - 1]
      if (!last || last.type !== 'assistant') {
        messages.value.push({ type: 'assistant', content: '', id: nextId() })
      }
      messages.value[messages.value.length - 1].content = delta
    },
    onTool(data) {
      if (data.tool_name) {
        messages.value.push({
          type: 'tool',
          toolName: data.tool_name,
          arguments: data.arguments,
          result: data.result,
          latencyMs: data.latency_ms,
          status: data.status,
          id: nextId(),
        })
      }
      if (data.chart) {
        messages.value.push({ type: 'chart', chart: data.chart, id: nextId() })
      }
      if (data.report) {
        messages.value.push({ type: 'report', report: data.report, id: nextId() })
      }
    },
    onApprovalRequired(data) {
      messages.value.push({
        type: 'approval',
        approval: { approvalId: data.approval_id, toolName: data.tool_name, arguments: data.arguments, description: data.description, status: 'pending' },
        busy: false,
        id: nextId(),
      })
    },
    onDone() {
      streaming.value = false
      loadUsage()
    },
    onError(msg) {
      errorMsg.value = msg
      streaming.value = false
    },
    onClose() {
      streaming.value = false
    },
  }
}

async function sendMessage(text, model) {
  if (!currentConv.value) {
    errorMsg.value = '请先新建或选择一个会话'
    return
  }
  messages.value.push({ type: 'user', content: text, id: nextId() })
  streaming.value = true
  errorMsg.value = ''
  try {
    await streamChat(currentConv.value.id, text, model, makeHandlers())
  } catch (e) {
    errorMsg.value = '请求失败：' + (e.message || e)
    streaming.value = false
  }
}

async function resolveApproval(approval, approve) {
  const m = messages.value.find(x => x.type === 'approval' && x.approval?.approvalId === approval.approvalId)
  if (m) {
    m.approval.status = approve ? 'approved' : 'rejected'
    m.busy = true
  }
  streaming.value = true
  errorMsg.value = ''
  try {
    await streamApprovalResolve(approval.approvalId, approve, makeHandlers())
  } catch (e) {
    errorMsg.value = '审批请求失败：' + (e.message || e)
    streaming.value = false
  }
}

onMounted(() => {
  loadConversations()
  loadUsage()
})
</script>

<style scoped>
.workbench {
  display: flex;
  align-items: flex-start;
  border: 1px solid var(--border-color);
  border-radius: var(--radius-card);
  background: var(--bg-card);
}
.chat-main {
  flex: 1;
  display: flex;
  flex-direction: column;
  min-width: 0;
}
.chat-head {
  padding: 14px 18px;
  border-bottom: 1px solid var(--border-color);
  background: var(--bg-card);
}
.head-title {
  font-weight: 700;
  font-size: 15px;
  color: var(--text-primary);
  display: flex;
  align-items: center;
  gap: 12px;
}
.usage {
  font-size: 12px;
  font-weight: 400;
  color: var(--text-muted);
}
.error-banner {
  padding: 8px 16px;
  background: #fee2e2;
  color: #b91c1c;
  font-size: 13px;
  border-top: 1px solid #fecaca;
}
</style>
