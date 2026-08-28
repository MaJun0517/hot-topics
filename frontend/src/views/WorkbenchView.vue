<template>
  <div class="workbench-frame" :class="{ 'details-closed': !detailsOpen, 'sidebar-collapsed': sidebarCollapsed }">
    <!-- 会话侧栏 -->
    <div class="wb-sidebar">
      <ConversationSidebar
        :conversations="conversations"
        :current-id="currentConv?.id"
        :loading="loadingConvs"
        @select="selectConversation"
        @create="createConversation"
        @rename="renameConversation"
        @delete="deleteConversation"
      />
    </div>

    <!-- 对话区：无落地页，始终显示聊天区（无会话时为空态 + 输入框，发送自动建会话） -->
    <div class="chat-main" :class="{ 'is-empty': !messages.length }">
      <div class="chat-header">
        <button class="panel-toggle" :title="sidebarCollapsed ? '展开会话栏' : '收起会话栏'" @click="sidebarCollapsed = !sidebarCollapsed">
          <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><rect x="3" y="3" width="18" height="18" rx="2"/><path d="M9 3v18"/></svg>
        </button>
        <span class="htitle" :title="currentConv?.title || '新对话'">{{ currentConv?.title || '新对话' }}</span>
        <button class="details-toggle" @click="detailsOpen = !detailsOpen">
          {{ detailsOpen ? '收起详情' : '📊 用量' }}
        </button>
      </div>
      <div v-if="errorMsg" class="error-banner">⚠ {{ errorMsg }}</div>
      <!-- 空会话：居中标题区（主标题 + 副标题 + 快捷提问；输入框由 is-empty 的 CSS 垂直居中） -->
      <div v-if="!messages.length" class="empty-hero">
        <div class="empty-title">{{ currentConv?.title || '新对话' }}</div>
        <div class="empty-sub">让 AI 分析热点、生成图表、导出报告、推送飞书…<span class="hl">自主完成任务</span></div>
        <div class="empty-chips">
          <button class="empty-chip" @click="sendMessage('今天微博最热的话题是什么？')">🔥 微博热搜</button>
          <button class="empty-chip" @click="sendMessage('帮我分析今天的整体热点趋势')">📈 趋势分析</button>
          <button class="empty-chip" @click="sendMessage('生成热点关键词图表的 ECharts 配置')">📊 生成图表</button>
        </div>
      </div>
      <MessageList
        :messages="messages"
        :conversation-id="currentConv?.id"
        @resolve-approval="resolveApproval"
        @regenerate="regenerate"
      />
      <ChatInput :disabled="streaming" :streaming="streaming" @send="sendMessage" @stop="onStop" />
    </div>

    <!-- 详情栏 -->
    <div class="wb-details" :class="{ open: detailsOpen && currentConv }">
      <DetailsPanel
        :visible="!!currentConv && detailsOpen"
        :conversation="currentConv"
        :usage="usage"
        :context="context"
        :events="events"
        @close="detailsOpen = false"
      />
    </div>
  </div>
</template>

<script setup>
import { ref, onMounted } from 'vue'
import ConversationSidebar from '../components/chat/ConversationSidebar.vue'
import MessageList from '../components/chat/MessageList.vue'
import ChatInput from '../components/chat/ChatInput.vue'
import DetailsPanel from '../components/chat/DetailsPanel.vue'
import {
  listConversations,
  createConversation as apiCreate,
  renameConversation as apiRename,
  deleteConversation as apiDelete,
  getMessages,
  getPendingApproval,
  getUsageSummary,
  getContext,
  streamChat,
  streamApprovalResolve,
  cancelConversation,
} from '../api/ai'

const conversations = ref([])
const currentConv = ref(null)
const messages = ref([])
const streaming = ref(false)
const loadingConvs = ref(false)
const errorMsg = ref('')
const usage = ref(null)
const context = ref(null) // 当前会话的上下文窗口用量
const model = ref('fast')
const detailsOpen = ref(false)
const sidebarCollapsed = ref(false) // 左侧会话栏折叠
const events = ref([]) // 编排事件日志
let abortController = null // 当前 SSE 请求的 AbortController（停止生成用）

let nodeSeq = 0
let eventSeq = 0
let stepsInTurn = 0
const nodeKey = () => `n_${++nodeSeq}`

function fmtTime(iso) {
  if (!iso) return ''
  const d = new Date(iso)
  return `${String(d.getHours()).padStart(2, '0')}:${String(d.getMinutes()).padStart(2, '0')}`
}

// --------- 编排事件日志（详情栏） ---------

function logEvent(type, detail, highlight = false) {
  events.value.unshift({ seq: ++eventSeq, type, detail, highlight })
}

// --------- 会话管理 ---------

async function loadConversations() {
  loadingConvs.value = true
  try {
    conversations.value = await listConversations()
    if (conversations.value.length && !currentConv.value) {
      await selectConversation(conversations.value[0])
    }
  } catch (e) {
    errorMsg.value = '加载会话失败：' + (e.response?.data?.detail || e.message)
  } finally {
    loadingConvs.value = false
  }
}

async function selectConversation(c) {
  if (abortController) {
    abortController.abort()
    abortController = null
  }
  currentConv.value = c
  messages.value = []
  streaming.value = false
  errorMsg.value = ''
  events.value = []
  stepsInTurn = 0
  loadContext(c.id)
  try {
    const msgs = await getMessages(c.id)
    messages.value = msgs.map(mapDbMessage)
    const pending = await getPendingApproval(c.id)
    if (pending) {
      messages.value.push({
        type: 'approval',
        approval: { approvalId: pending.id, toolName: pending.tool_name, arguments: pending.arguments, description: pending.description, status: 'pending' },
        busy: false,
        key: nodeKey(),
      })
    }
  } catch (e) {
    errorMsg.value = '加载消息失败：' + (e.response?.data?.detail || e.message)
  }
}

function mapDbMessage(m) {
  if (m.role === 'user') return { type: 'user', content: m.content, id: m.id, time: fmtTime(m.created_at) }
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
      events.value = []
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

async function loadContext(id) {
  try {
    context.value = await getContext(id)
  } catch (_) { /* 上下文统计加载失败不阻塞 */ }
}

// --------- 流式消息（turn 分组 + 深潜/统计/尾部节点） ---------

function removeDeep() {
  for (let i = messages.value.length - 1; i >= 0; i--) {
    if (messages.value[i].type === 'deep-diving') messages.value.splice(i, 1)
  }
}
function startDeep() {
  removeDeep()
  messages.value.push({ type: 'deep-diving', startedAt: Date.now(), key: nodeKey() })
}
function lastAssistantContent() {
  for (let i = messages.value.length - 1; i >= 0; i--) {
    const m = messages.value[i]
    if (m.type === 'assistant' && m.content) return m.content
  }
  return ''
}

function markAssistantDone() {
  // 把最后一段仍在"打字机"状态的 assistant 消息复位，立即补全文本
  for (let i = messages.value.length - 1; i >= 0; i--) {
    const m = messages.value[i]
    if (m.type === 'assistant' && m.streaming) {
      m.streaming = false
      break
    }
  }
}

function makeHandlers() {
  return {
    onDelta(delta) {
      markAssistantDone() // 新一步到来，上一段停止打字机
      stepsInTurn += 1
      messages.value.push({ type: 'assistant', content: delta, streaming: true, key: nodeKey() })
      logEvent('assistant_delta', `第 ${stepsInTurn} 步`, false)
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
          key: nodeKey(),
        })
        logEvent('tool', `${data.tool_name} · ${((data.latency_ms || 0) / 1000).toFixed(1)}s`, data.status === 'error')
      }
      if (data.chart) messages.value.push({ type: 'chart', chart: data.chart, key: nodeKey() })
      if (data.report) messages.value.push({ type: 'report', report: data.report, key: nodeKey() })
    },
    onApprovalRequired(data) {
      markAssistantDone()
      removeDeep()
      messages.value.push({
        type: 'approval',
        approval: { approvalId: data.approval_id, toolName: data.tool_name, arguments: data.arguments, description: data.description, status: 'pending' },
        busy: false,
        key: nodeKey(),
      })
      logEvent('approval_required', `${data.tool_name} 待确认`, true)
    },
    onDone(data) {
      markAssistantDone()
      removeDeep()
      streaming.value = false
      if (currentConv.value?.id) loadContext(currentConv.value.id) // 上下文用量随轮次增长
      const usage = data.usage || {}
      messages.value.push({
        type: 'stats',
        stats: { steps: Math.max(stepsInTurn, 1), toolRounds: data.tool_rounds || 0, usage, cost: data.cost },
        key: nodeKey(),
      })
      messages.value.push({ type: 'turn-tail', content: lastAssistantContent(), key: nodeKey() })
      logEvent('done', `usage ${usage.total_tokens || 0} tok · ¥${data.cost ?? 0}`, true)
      stepsInTurn = 0
      loadUsage()
    },
    onError(msg) {
      markAssistantDone()
      removeDeep()
      streaming.value = false
      errorMsg.value = msg
      stepsInTurn = 0
    },
    onClose() {
      markAssistantDone()
      removeDeep()
      streaming.value = false
    },
  }
}

async function sendMessage(text, mdl) {
  if (!currentConv.value) {
    await createConversation() // 无会话时发送 → 自动新建
  }
  if (mdl) model.value = mdl
  messages.value.push({ type: 'user', content: text, key: nodeKey(), time: fmtTime(new Date().toISOString()) })
  // 新会话首条消息后同步侧栏标题（后端 add_message 已改名，前端本地同步）
  const conv = currentConv.value
  if (conv && (!conv.title || conv.title === '新对话')) {
    conv.title = text.slice(0, 40) || '新对话'
    const idx = conversations.value.findIndex(x => x.id === conv.id)
    if (idx >= 0) conversations.value[idx] = { ...conversations.value[idx], title: conv.title }
  }
  streaming.value = true
  errorMsg.value = ''
  stepsInTurn = 0
  abortController = new AbortController()
  logEvent('turn/start', text.slice(0, 14) + '…', true)
  startDeep()
  try {
    await streamChat(currentConv.value.id, text, model.value, makeHandlers(), { signal: abortController.signal })
  } catch (e) {
    errorMsg.value = '请求失败：' + (e.message || e)
    streaming.value = false
    removeDeep()
  } finally {
    abortController = null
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
  abortController = new AbortController()
  logEvent(approve ? 'approval.approve' : 'approval.reject', approval.toolName, true)
  startDeep()
  try {
    await streamApprovalResolve(approval.approvalId, approve, makeHandlers(), { signal: abortController.signal })
  } catch (e) {
    errorMsg.value = '审批请求失败：' + (e.message || e)
    streaming.value = false
    removeDeep()
  } finally {
    abortController = null
  }
}

function onStop() {
  // 停止生成：通知后端停止 agent 循环 + 立即断开 SSE（onClose 复位 streaming）
  const id = currentConv.value?.id
  if (!id) return
  cancelConversation(id).catch(() => {})
  if (abortController) abortController.abort()
}

function regenerate() {
  for (let i = messages.value.length - 1; i >= 0; i--) {
    if (messages.value[i].type === 'user') {
      sendMessage(messages.value[i].content)
      return
    }
  }
}

onMounted(() => {
  loadConversations()
  loadUsage()
})
</script>

<style scoped>
.workbench-frame {
  display: grid;
  grid-template-columns: 260px minmax(0, 1fr) 320px;
  /* 全屏铺满：MainLayout 对 /ai 路由加了 fullbleed（shell-content padding 归零） */
  height: 100vh;
  min-height: 440px;
  border-radius: 16px;
  overflow: hidden;
  background: transparent; /* 页面背景透出，让对话卡悬浮 */
  transition: grid-template-columns 0.2s ease;
}
.workbench-frame.details-closed {
  grid-template-columns: 260px minmax(0, 1fr) 0px;
}
.workbench-frame.sidebar-collapsed {
  /* 折叠但留一点信息：窄栏显示会话标题截断（不全部收起） */
  grid-template-columns: 120px minmax(0, 1fr) 320px;
}
.workbench-frame.sidebar-collapsed.details-closed {
  grid-template-columns: 120px minmax(0, 1fr) 0px;
}
.wb-sidebar {
  min-width: 0;
  overflow: hidden;
  background: transparent; /* 无分界线：与会话栏同底，由悬浮卡区分 */
}
.chat-main {
  position: relative; /* 输入框绝对定位悬浮的参照 */
  min-width: 0;
  display: flex;
  flex-direction: column;
  background: var(--bg-card);
  border-radius: 18px;
  /* 双层阴影让卡片明显悬浮（近影 + 远投影） */
  box-shadow: 0 1px 3px rgba(23, 43, 99, 0.06), 0 10px 32px rgba(23, 43, 99, 0.12);
  margin: 14px; /* 对话区：四周留白，保持原样不动 */
  overflow: hidden;
}
.wb-details {
  min-width: 0;
  overflow: hidden;
}

/* ---- 空会话：居中标题区 + 输入框垂直居中 ---- */
.chat-main.is-empty .empty-hero {
  position: absolute;
  left: 0;
  right: 0;
  top: 39%;
  transform: translateY(-100%); /* 底部对齐输入框顶部上方 */
  text-align: center;
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 12px;
  padding: 0 24px 20px;
  z-index: 1;
  pointer-events: none;
}
.chat-main.is-empty .empty-hero .empty-title {
  font-size: 26px;
  font-weight: 700;
  color: var(--text-primary);
}
.chat-main.is-empty .empty-hero .empty-sub {
  font-size: 13px;
  color: var(--text-secondary);
}
.chat-main.is-empty .empty-hero .empty-sub .hl {
  color: var(--color-accent);
}
.chat-main.is-empty .empty-hero .empty-chips {
  display: flex;
  gap: 8px;
  flex-wrap: wrap;
  justify-content: center;
  pointer-events: auto; /* chips 可点击 */
}
.chat-main.is-empty .empty-hero .empty-chip {
  font-size: 12px;
  color: var(--text-secondary);
  background: var(--bg-secondary);
  border: 1px solid var(--border-node);
  border-radius: 999px;
  padding: 6px 14px;
  cursor: pointer;
  font-family: inherit;
  transition: all 0.15s;
}
.chat-main.is-empty .empty-hero .empty-chip:hover {
  color: var(--color-accent);
  border-color: var(--color-accent);
  background: var(--bg-card);
}
.chat-main.is-empty .chat-input-wrap {
  top: 50%;
  bottom: auto;
  transform: translateY(-50%);
}

/* ---- 会话态 header ---- */
.chat-header {
  display: flex;
  align-items: center;
  gap: 8px;
  padding: 12px 18px;
  background: transparent;
  flex: none;
}
.htitle {
  font-size: 14px;
  font-weight: 600;
  color: var(--text-primary);
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
  padding: 3px 8px;
  border-radius: 8px;
  min-width: 0;
}
.model-chip {
  flex: none;
}
.panel-toggle {
  flex: none;
  width: 28px;
  height: 28px;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  border-radius: 8px;
  color: var(--text-muted);
  transition: all 0.15s;
}
.panel-toggle:hover {
  color: var(--text-primary);
  background: var(--bg-node-hover);
}
.details-toggle {
  margin-left: auto;
  flex: none;
  font-size: 12px;
  color: var(--text-muted);
  padding: 4px 10px;
  border-radius: 8px;
  border: 1px solid var(--border-node);
  background: var(--bg-card);
  transition: all 0.15s;
}
.details-toggle:hover {
  color: var(--text-primary);
  background: var(--bg-node-hover);
}
.error-banner {
  flex: none;
  padding: 8px 16px;
  font-size: 13px;
  color: var(--color-error);
  background: var(--color-error-bg);
  border-bottom: 1px solid var(--border-node);
}

/* 窄桌面适配（≤1100px 紧凑布局，隐藏详情栏） */
@media (max-width: 1100px) {
  .workbench-frame,
  .workbench-frame.details-closed {
    grid-template-columns: 260px minmax(0, 1fr);
  }
  .wb-details {
    display: none;
  }
}
</style>
