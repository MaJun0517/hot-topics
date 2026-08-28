<template>
  <aside class="sidebar">
    <div class="sidebar-top">
      <button class="btn-new" :disabled="creating" @click="handleCreate">
        <svg width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M12 5v14M5 12h14"/></svg>
        <span>{{ creating ? '创建中…' : '新建对话' }}</span>
      </button>
    </div>
    <div class="search-row">
      <div class="search-box">
        <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><circle cx="11" cy="11" r="7"/><path d="M21 21l-4-4"/></svg>
        <input v-model="query" type="search" placeholder="搜索会话…" />
      </div>
    </div>
    <div class="section-label">会话</div>
    <div class="conv-list">
      <div
        v-for="c in filtered"
        :key="c.id"
        class="conv-item"
        :class="{ active: c.id === currentId && editingId !== c.id, editing: editingId === c.id, confirming: confirmingId === c.id }"
        @click="onItemClick(c)"
        @dblclick="startRename(c)"
      >
        <!-- 内联重命名 -->
        <input
          v-if="editingId === c.id"
          ref="renameInput"
          v-model="editText"
          class="rename-input"
          placeholder="会话标题"
          @click.stop
          @keydown.enter.prevent="commitRename(c)"
          @keydown.esc="cancelRename"
          @blur="commitRename(c)"
        />
        <span v-else class="conv-main">
          <span class="conv-title">{{ c.title }}</span>
          <span class="conv-time">{{ relativeTime(c.updated_at) }}</span>
        </span>

        <!-- 内联删除确认 -->
        <span v-if="confirmingId === c.id" class="conv-ops confirm-ops" @keydown.esc.stop="cancelDelete">
          <span class="confirm-label">确认删除？</span>
          <button class="op confirm-yes" title="确认删除" @click.stop="confirmDelete(c)">✓</button>
          <button class="op op-danger" title="取消" @click.stop="cancelDelete">✕</button>
        </span>
        <span v-else-if="editingId !== c.id" class="conv-ops">
          <button class="op" title="重命名" @click.stop="startRename(c)">✏️</button>
          <button class="op op-danger" title="删除" @click.stop="startDelete(c)">🗑</button>
        </span>
      </div>
      <div v-if="filtered.length === 0 && !loading" class="conv-empty">
        {{ conversations.length === 0 ? '还没有会话，点「新建对话」开始' : '无匹配会话' }}
      </div>
    </div>
  </aside>
</template>

<script setup>
import { ref, computed, nextTick } from 'vue'

const props = defineProps({
  conversations: { type: Array, default: () => [] },
  currentId: { type: Number, default: null },
  loading: { type: Boolean, default: false },
})

const emit = defineEmits(['select', 'create', 'rename', 'delete'])

const creating = ref(false)
const query = ref('')
const editingId = ref(null)
const confirmingId = ref(null)
const editText = ref('')
const renameInput = ref(null)

const filtered = computed(() => {
  const q = query.value.trim().toLowerCase()
  if (!q) return props.conversations
  return props.conversations.filter(c => (c.title || '').toLowerCase().includes(q))
})

function relativeTime(iso) {
  if (!iso) return ''
  const diff = Date.now() - new Date(iso).getTime()
  const min = Math.floor(diff / 60000)
  if (min < 1) return '刚刚'
  if (min < 60) return `${min} 分钟前`
  const hr = Math.floor(min / 60)
  if (hr < 24) return `${hr} 小时前`
  const day = Math.floor(hr / 24)
  if (day < 30) return `${day} 天前`
  return new Date(iso).toLocaleDateString('zh-CN')
}

async function handleCreate() {
  creating.value = true
  try {
    emit('create')
  } finally {
    creating.value = false
  }
}

// --------- 内联重命名（替代原生 prompt） ---------

function startRename(c) {
  editingId.value = c.id
  confirmingId.value = null
  editText.value = c.title
  nextTick(() => {
    renameInput.value?.focus()
    renameInput.value?.select()
  })
}

function commitRename(c) {
  if (editingId.value !== c.id) return
  const t = editText.value.trim()
  editingId.value = null
  if (t && t !== c.title) emit('rename', c, t)
}

function cancelRename() {
  editingId.value = null
}

// --------- 内联删除确认（替代原生 confirm） ---------

function startDelete(c) {
  confirmingId.value = c.id
  editingId.value = null
}

function cancelDelete() {
  confirmingId.value = null
}

function confirmDelete(c) {
  confirmingId.value = null
  emit('delete', c)
}

function onItemClick(c) {
  if (editingId.value === c.id || confirmingId.value === c.id) return
  emit('select', c)
}
</script>

<style scoped>
.sidebar {
  width: 100%;
  height: 100%;
  background: var(--bg-sidebar);
  display: flex;
  flex-direction: column;
  min-height: 0;
}
.sidebar-top {
  padding: 12px 12px 8px;
}
.btn-new {
  width: 100%;
  display: flex;
  align-items: center;
  justify-content: center;
  gap: 6px;
  padding: 8px 16px;
  border-radius: 12px;
  background: var(--bg-card);
  border: 1px solid var(--border-node);
  font-size: 14px;
  font-weight: 500;
  color: var(--text-primary);
  cursor: pointer;
  transition: background 0.15s;
}
.btn-new:hover:not(:disabled) {
  background: var(--bg-node-hover);
}
.btn-new:disabled {
  opacity: 0.5;
  cursor: not-allowed;
}
.search-row {
  padding: 0 12px 8px;
}
.search-box {
  display: flex;
  align-items: center;
  gap: 6px;
  padding: 0 10px;
  height: 34px;
  border-radius: 10px;
  background: var(--bg-card);
  border: 1px solid var(--border-node);
  color: var(--text-muted);
}
.search-box:focus-within {
  border-color: var(--color-accent);
  box-shadow: 0 0 0 3px rgba(79, 124, 255, 0.15);
}
.search-box input {
  flex: 1;
  border: none;
  outline: none;
  background: transparent;
  font-size: 13px;
  color: var(--text-primary);
}
.section-label {
  padding: 8px 16px 4px;
  font-size: 12px;
  font-weight: 600;
  color: var(--text-muted);
  letter-spacing: 0.3px;
}
.conv-list {
  flex: 1;
  overflow-y: auto;
  padding: 4px 8px 12px;
  min-height: 0;
}
.conv-item {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 6px;
  padding: 8px 10px;
  border-radius: 8px;
  cursor: pointer;
  margin-bottom: 2px;
  transition: background 0.15s;
  position: relative;
}
.conv-main {
  display: flex;
  flex-direction: column;
  min-width: 0;
  flex: 1;
}
.conv-item:hover {
  background: var(--bg-node-hover);
}
.conv-item.active {
  background: var(--bg-node-hover);
  box-shadow: inset 2px 0 0 var(--color-accent);
}
.conv-item.confirming {
  background: var(--color-error-bg);
}
.rename-input {
  flex: 1;
  min-width: 0;
  border: 1px solid var(--color-accent);
  border-radius: 6px;
  padding: 4px 8px;
  font-size: 13px;
  font-family: inherit;
  color: var(--text-primary);
  background: var(--bg-card);
  outline: none;
}
.conv-title {
  font-size: 13px;
  font-weight: 500;
  color: var(--text-primary);
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}
.conv-time {
  font-size: 11px;
  color: var(--text-muted);
}
.conv-ops {
  display: flex;
  gap: 2px;
  opacity: 0;
  transition: opacity 0.15s;
  align-items: center;
  flex: none;
}
.conv-item:hover .conv-ops,
.conv-item.confirming .conv-ops {
  opacity: 1;
}
.confirm-ops {
  gap: 3px;
}
.confirm-label {
  font-size: 11px;
  color: var(--color-error);
  white-space: nowrap;
  margin-right: 2px;
}
.op {
  border: none;
  background: none;
  cursor: pointer;
  font-size: 12px;
  padding: 2px 4px;
  border-radius: 4px;
}
.op:hover {
  background: var(--bg-node-hover);
}
.op-danger:hover {
  background: var(--color-error-bg);
}
.confirm-yes {
  color: var(--color-success);
  font-weight: 700;
}
.conv-empty {
  font-size: 12px;
  color: var(--text-muted);
  text-align: center;
  padding: 20px 8px;
}
</style>
