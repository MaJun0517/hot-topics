// AI 工作台 API — 会话/消息/审批/用量 REST + SSE 流式客户端
// 复用 api/index.js 的 axios 实例（自动带 Token 头）；SSE 用原生 fetch + ReadableStream。

import api from './index'

// --------- 会话 CRUD ---------

export function listConversations() {
  return api.get('/ai/conversations/').then(r => r.data)
}

export function createConversation(title) {
  return api.post('/ai/conversations/', { title }).then(r => r.data)
}

export function renameConversation(id, title) {
  return api.put(`/ai/conversations/${id}/`, { title }).then(r => r.data)
}

export function deleteConversation(id) {
  return api.delete(`/ai/conversations/${id}/`)
}

// --------- 消息 / 审批 / 用量 ---------

export function getMessages(id) {
  return api.get(`/ai/conversations/${id}/messages/`).then(r => r.data)
}

export function getPendingApproval(id) {
  return api.get(`/ai/conversations/${id}/pending-approval/`).then(r => r.data)
}

export function getContext(id) {
  return api.get(`/ai/conversations/${id}/context/`).then(r => r.data)
}

export function getUsageSummary(days = 30) {
  return api.get('/ai/usage/summary/', { params: { days } }).then(r => r.data)
}

// --------- 报告下载（Token 头拿 blob） ---------

export async function downloadReport(filename) {
  const token = localStorage.getItem('auth_token')
  const resp = await fetch(`/api/ai/reports/download/${filename}/`, {
    headers: { Authorization: `Token ${token}` },
  })
  if (!resp.ok) throw new Error(`下载失败 HTTP ${resp.status}`)
  const blob = await resp.blob()
  const url = URL.createObjectURL(blob)
  const a = document.createElement('a')
  a.href = url
  a.download = filename
  document.body.appendChild(a)
  a.click()
  a.remove()
  URL.revokeObjectURL(url)
}

// --------- SSE 流式客户端 ---------
// 后端事件：assistant_delta / tool(含 chart/report 字段) / approval_required / done / error

function authHeaders() {
  // 未登录不带头（后端走 guest 匿名作用域）；登录后带上个人 token
  const token = localStorage.getItem('auth_token')
  const headers = { 'Content-Type': 'application/json' }
  if (token) headers.Authorization = `Token ${token}`
  return headers
}

function dispatchEvent(data, handlers) {
  const h = handlers || {}
  switch (data.event) {
    case 'assistant_delta':
      h.onDelta && h.onDelta(data.delta)
      break
    case 'tool':
      // 同一工具消息可能发多条 tool 事件：tool_name=执行详情 / chart=图表 / report=报告
      h.onTool && h.onTool(data)
      break
    case 'approval_required':
      h.onApprovalRequired && h.onApprovalRequired(data)
      break
    case 'step_end':
      // 一步 LLM 文本已流式完毕：前端补全当前气泡，下一 token 开新气泡
      h.onStepEnd && h.onStepEnd()
      break
    case 'done':
      h.onDone && h.onDone(data)
      break
    case 'error':
      h.onError && h.onError(data.message || '发生错误')
      break
    default:
      h.onEvent && h.onEvent(data)
  }
}

async function consumeSSE(resp, handlers) {
  const h = handlers || {}
  try {
    if (!resp.ok) {
      let msg = `HTTP ${resp.status}`
      try {
        const j = await resp.json()
        msg = j.detail || msg
      } catch (_) { /* ignore */ }
      h.onError && h.onError(msg)
      return
    }
    const reader = resp.body.getReader()
    const decoder = new TextDecoder('utf-8')
    let buf = ''
    for (;;) {
      let value
      try {
        const r = await reader.read()
        if (r.done) break
        value = r.value
      } catch (e) {
        if (e?.name === 'AbortError') break // 用户点了停止生成
        throw e
      }
      buf += decoder.decode(value, { stream: true })
      let idx
      while ((idx = buf.indexOf('\n\n')) >= 0) {
        const raw = buf.slice(0, idx)
        buf = buf.slice(idx + 2)
        const line = raw.split('\n').find(l => l.startsWith('data:'))
        if (!line) continue
        let data
        try {
          data = JSON.parse(line.slice(5).trim())
        } catch (_) {
          continue
        }
        dispatchEvent(data, h)
      }
    }
  } finally {
    h.onClose && h.onClose()
  }
}

export async function streamChat(conversationId, message, model, handlers, opts = {}) {
  let resp
  try {
    resp = await fetch(`/api/ai/conversations/${conversationId}/stream/`, {
      method: 'POST',
      headers: authHeaders(),
      body: JSON.stringify({ message, model }),
      signal: opts.signal,
    })
  } catch (e) {
    if (e?.name === 'AbortError') {
      handlers?.onClose && handlers.onClose() // 停止生成时也要复位 streaming
      return
    }
    throw e
  }
  return consumeSSE(resp, handlers)
}

export function cancelConversation(id) {
  return api.post(`/ai/conversations/${id}/cancel/`)
}

export async function streamApprovalResolve(approvalId, approve, handlers, opts = {}) {
  let resp
  try {
    resp = await fetch(`/api/ai/approvals/${approvalId}/resolve/`, {
      method: 'POST',
      headers: authHeaders(),
      body: JSON.stringify({ approve }),
      signal: opts.signal,
    })
  } catch (e) {
    if (e?.name === 'AbortError') {
      handlers?.onClose && handlers.onClose()
      return
    }
    throw e
  }
  return consumeSSE(resp, handlers)
}
