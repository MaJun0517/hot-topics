<template>
  <div class="workbench-frame" :class="{ 'details-closed': !detailsOpen }">
    <!-- 会话侧栏 -->
    <div class="wb-sidebar" :class="{ open: sidebarOpen }">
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

    <!-- 对话区 -->
    <div class="chat-main">
      <!-- 落地开场视图（无当前会话，参考 dsh） -->
      <div v-if="!currentConv" class="landing">
        <div class="landing-inner">
          <div class="landing-title">探索未至之境 <span class="badge">预览版</span></div>
          <div class="landing-sub">让 AI 分析热点、生成图表、导出报告、推送飞书…<span class="hl">自主完成任务</span></div>
          <div class="landing-chips">
            <label class="chip">模型
              <select v-model="model" class="model-select">
                <option value="fast">DeepSeek-V4-Flash</option>
                <option value="reason">DeepSeek-V4-Pro</option>
              </select>
            </label>
          </div>
          <div class="composer-big">
            <textarea
              v-model="landingText"
              placeholder="描述你想分析的热点问题…"
              @keydown.enter.exact.prevent="sendFromLanding"
            ></textarea>
            <div class="composer-big-foot">
              <span class="composer-hint">提示：如「今天微博最热的话题是什么？」</span>
              <button class="send" :class="{ disabled: !landingText.trim() || streaming }" @click="sendFromLanding">
                <span>发送</span>
                <span class="send-circle">
                  <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2"><path d="M22 2L11 13M22 2l-7 20-4-9-9-4 20-7z"/></svg>
                </span>
              </button>
            </div>
          </div>
        </div>
      </div>

      <!-- 会话态 -->
      <template v-else>
        <div class="chat-header">
          <button class="hamburger" aria-label="菜单" @click="sidebarOpen = !sidebarOpen">☰</button>
          <span class="htitle" :title="currentConv.title">{{ currentConv.title }}</span>
          <span class="chip model-chip">{{ model === 'reason' ? 'DeepSeek-V4-Pro' : 'DeepSeek-V4-Flash' }}</span>
          <button class="details-toggle" @click="detailsOpen = !detailsOpen">
            {{ detailsOpen ? '收起详情' : '📊 用量' }}
          </button>
        </div>
        <div v-if="errorMsg" class="error-banner">⚠ {{ errorMsg }}</div>
        <MessageList
          :messages="messages"
          :conversation-id="currentConv?.id"
          @resolve-approval="resolveApproval"
          @regenerate="regenerate"
        />
        <ChatInput :disabled="streaming" @send="sendMessage" />
      </template>
    </div>

    <!-- 详情栏 -->
    <div class="wb-details" :class="{ open: detailsOpen && currentConv }">
      <DetailsPanel
        :visible="!!currentConv && detailsOpen"
        :conversation="currentConv"
        :usage="usage"
        :events="events"
        @close="detailsOpen = false"
      />
    </div>

    <!-- 移动端侧栏遮罩 -->
    <div v-if="sidebarOpen" class="wb-mask" @click="sidebarOpen = false"></div>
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
const model = ref('fast')
const detailsOpen = ref(true)
const sidebarOpen = ref(false)
const landingText = ref('')
const events = ref([]) // 编排事件日志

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
  currentConv.value = c
  messages.value = []
  streaming.value = false
  errorMsg.value = ''
  events.value = []
  stepsInTurn = 0
  detailsOpen.value = true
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

function makeHandlers() {
  return {
    onDelta(delta) {
      stepsInTurn += 1
      messages.value.push({ type: 'assistant', content: delta, key: nodeKey() })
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
      removeDeep()
      streaming.value = false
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
      removeDeep()
      streaming.value = false
      errorMsg.value = msg
      stepsInTurn = 0
    },
    onClose() {
      removeDeep()
      streaming.value = false
    },
  }
}

async function sendMessage(text, mdl) {
  if (!currentConv.value) {
    errorMsg.value = '请先新建或选择一个会话'
    return
  }
  if (mdl) model.value = mdl
  messages.value.push({ type: 'user', content: text, key: nodeKey(), time: fmtTime(new Date().toISOString()) })
  streaming.value = true
  errorMsg.value = ''
  stepsInTurn = 0
  logEvent('turn/start', text.slice(0, 14) + '…', true)
  startDeep()
  try {
    await streamChat(currentConv.value.id, text, model.value, makeHandlers())
  } catch (e) {
    errorMsg.value = '请求失败：' + (e.message || e)
    streaming.value = false
    removeDeep()
  }
}

async function sendFromLanding() {
  const text = landingText.value.trim()
  if (!text || streaming.value) return
  if (!currentConv.value) await createConversation()
  landingText.value = ''
  sendMessage(text, model.value)
}

async function resolveApproval(approval, approve) {
  const m = messages.value.find(x => x.type === 'approval' && x.approval?.approvalId === approval.approvalId)
  if (m) {
    m.approval.status = approve ? 'approved' : 'rejected'
    m.busy = true
  }
  streaming.value = true
  errorMsg.value = ''
  logEvent(approve ? 'approval.approve' : 'approval.reject', approval.toolName, true)
  startDeep()
  try {
    await streamApprovalResolve(approval.approvalId, approve, makeHandlers())
  } catch (e) {
    errorMsg.value = '审批请求失败：' + (e.message || e)
    streaming.value = false
    removeDeep()
  }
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
  height: calc(100vh - 112px);
  min-height: 440px;
  border: 1px solid var(--border-node);
  border-radius: var(--radius-card);
  overflow: hidden;
  background: var(--bg-card);
  transition: grid-template-columns 0.2s ease;
}
.workbench-frame.details-closed {
  grid-template-columns: 260px minmax(0, 1fr) 0px;
}
.wb-sidebar {
  min-width: 0;
  overflow: hidden;
  background: var(--bg-sidebar);
}
.chat-main {
  min-width: 0;
  display: flex;
  flex-direction: column;
  background: var(--bg-primary);
  overflow: hidden;
}
.wb-details {
  min-width: 0;
  overflow: hidden;
}

/* ---- 落地开场视图 ---- */
.landing {
  flex: 1;
  display: flex;
  align-items: center;
  justify-content: center;
  overflow-y: auto;
  background: var(--bg-tint);
}
.landing-inner {
  width: 100%;
  max-width: 720px;
  padding: 32px 40px;
}
.landing-title {
  display: flex;
  align-items: center;
  justify-content: center;
  gap: 10px;
  font-size: 30px;
  font-weight: 700;
  color: var(--text-primary);
  margin-bottom: 12px;
}
.badge {
  font-size: 11px;
  font-weight: 600;
  color: var(--color-accent-strong);
  background: var(--bubble-user-bg);
  padding: 2px 10px;
  border-radius: 999px;
}
.landing-sub {
  font-size: 14px;
  color: var(--text-secondary);
  margin-bottom: 20px;
  text-align: center;
}
.landing-sub .hl {
  color: var(--color-accent);
}
.landing-chips {
  display: flex;
  justify-content: center;
  gap: 8px;
  margin-bottom: 16px;
}
.chip {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  padding: 4px 12px;
  border-radius: 24px;
  border: 1px solid var(--border-node);
  background: var(--bg-card);
  font-size: 13px;
  font-weight: 500;
  color: var(--text-secondary);
}
.model-select {
  border: none;
  background: transparent;
  font: inherit;
  color: var(--text-primary);
  outline: none;
  cursor: pointer;
}
.composer-big {
  border: 1px solid var(--border-node);
  border-radius: 16px;
  background: var(--bg-card);
  box-shadow: var(--shadow-card);
  transition: border-color 0.2s, box-shadow 0.2s;
}
.composer-big:focus-within {
  border-color: var(--color-accent);
  box-shadow: 0 0 0 3px rgba(79, 124, 255, 0.12);
}
.composer-big textarea {
  width: 100%;
  border: none;
  outline: none;
  resize: none;
  background: transparent;
  padding: 16px 18px 6px;
  min-height: 96px;
  font-size: 15px;
  line-height: 1.6;
  color: var(--text-primary);
}
.composer-big-foot {
  display: flex;
  align-items: center;
  gap: 8px;
  padding: 4px 12px 12px;
}
.composer-hint {
  font-size: 12px;
  color: var(--text-muted);
}
.send {
  margin-left: auto;
  display: inline-flex;
  align-items: center;
  gap: 8px;
  font-size: 14px;
  font-weight: 500;
  color: var(--text-secondary);
}
.send .send-circle {
  width: 30px;
  height: 30px;
  border-radius: 50%;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  background: var(--color-accent);
  color: #fff;
  transition: background 0.15s;
}
.send:hover:not(.disabled) .send-circle {
  background: var(--color-accent-strong);
}
.send.disabled {
  color: var(--text-muted);
}
.send.disabled .send-circle {
  background: var(--text-muted);
  opacity: 0.45;
}

/* ---- 会话态 header ---- */
.chat-header {
  display: flex;
  align-items: center;
  gap: 8px;
  padding: 10px 14px;
  border-bottom: 1px solid var(--border-node);
  background: var(--bg-card);
  flex: none;
}
.hamburger {
  display: none;
  font-size: 16px;
  padding: 2px 6px;
  border-radius: 8px;
  color: var(--text-secondary);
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

/* ---- 移动端 ---- */
.wb-mask {
  display: none;
}
@media (max-width: 1100px) {
  .workbench-frame,
  .workbench-frame.details-closed {
    grid-template-columns: 260px minmax(0, 1fr);
  }
  .wb-details {
    display: none;
  }
}
@media (max-width: 800px) {
  .workbench-frame,
  .workbench-frame.details-closed {
    grid-template-columns: 1fr;
  }
  .wb-sidebar {
    position: fixed;
    left: 0;
    top: 0;
    bottom: 0;
    width: 260px;
    z-index: 30;
    transform: translateX(-100%);
    transition: transform 0.25s ease;
  }
  .wb-sidebar.open {
    transform: translateX(0);
  }
  .wb-mask {
    display: block;
    position: fixed;
    inset: 0;
    background: rgba(0, 0, 0, 0.4);
    z-index: 25;
  }
  .hamburger {
    display: inline-flex;
  }
}
</style>
