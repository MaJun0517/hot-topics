<template>
  <aside class="sidebar">
    <div class="sidebar-head">
      <span class="sidebar-title">会话</span>
      <button class="btn-new" :disabled="creating" @click="handleCreate">
        {{ creating ? '…' : '＋ 新建' }}
      </button>
    </div>
    <input
      v-model="query"
      class="conv-search"
      type="search"
      placeholder="搜索会话…"
    />
    <div class="conv-list">
      <div
        v-for="c in filtered"
        :key="c.id"
        class="conv-item"
        :class="{ active: c.id === currentId }"
        @click="$emit('select', c)"
        @dblclick="startRename(c)"
      >
        <span class="conv-main">
          <span class="conv-title">{{ c.title }}</span>
          <span class="conv-time">{{ relativeTime(c.updated_at) }}</span>
        </span>
        <span class="conv-ops">
          <button class="op" title="重命名" @click.stop="startRename(c)">✏️</button>
          <button class="op op-danger" title="删除" @click.stop="handleDelete(c)">🗑</button>
        </span>
      </div>
      <div v-if="filtered.length === 0 && !loading" class="conv-empty">
        {{ conversations.length === 0 ? '还没有会话，点「新建」开始' : '无匹配会话' }}
      </div>
    </div>
  </aside>
</template>

<script setup>
import { ref, computed } from 'vue'

const props = defineProps({
  conversations: { type: Array, default: () => [] },
  currentId: { type: Number, default: null },
  loading: { type: Boolean, default: false },
})

const emit = defineEmits(['select', 'create', 'rename', 'delete'])

const creating = ref(false)
const query = ref('')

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

function startRename(c) {
  const title = prompt('重命名会话：', c.title)
  if (title && title.trim()) emit('rename', c, title.trim())
}

function handleDelete(c) {
  if (confirm(`删除会话「${c.title}」？此操作不可恢复。`)) emit('delete', c)
}
</script>

<style scoped>
.sidebar {
  width: 240px;
  border-right: 1px solid var(--border-color);
  background: var(--bg-card);
  display: flex;
  flex-direction: column;
  flex-shrink: 0;
  position: sticky;
  top: 56px;
  align-self: flex-start;
  border-radius: var(--radius-card) 0 0 var(--radius-card);
}
.sidebar-head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  padding: 14px;
  border-bottom: 1px solid var(--border-color);
}
.sidebar-title {
  font-weight: 700;
  font-size: 15px;
  color: var(--text-primary);
}
.btn-new {
  border: none;
  background: var(--color-accent);
  color: #fff;
  font-size: 12px;
  padding: 5px 12px;
  border-radius: 12px;
  cursor: pointer;
  transition: background 0.2s;
}
.btn-new:hover:not(:disabled) {
  background: var(--color-accent-strong);
}
.btn-new:disabled {
  opacity: 0.5;
  cursor: not-allowed;
}
.conv-search {
  margin: 4px 10px 6px;
  padding: 6px 10px;
  border: 1px solid var(--border-color);
  border-radius: 8px;
  font-size: 12px;
  color: var(--text-primary);
  background: var(--bg-secondary);
  outline: none;
  width: calc(100% - 20px);
}
.conv-search:focus {
  border-color: var(--color-accent);
}
.conv-list {
  padding: 8px;
}
.conv-item {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 6px;
  padding: 8px 10px;
  border-radius: 8px;
  cursor: pointer;
  margin-bottom: 4px;
  transition: background 0.15s;
}
.conv-main {
  display: flex;
  flex-direction: column;
  min-width: 0;
  flex: 1;
}
.conv-item:hover {
  background: var(--bg-card-hover);
}
.conv-item.active {
  background: var(--bg-card-hover);
  box-shadow: inset 2px 0 0 var(--color-accent);
}
.conv-title {
  font-size: 13px;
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
}
.conv-item:hover .conv-ops {
  opacity: 1;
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
  background: var(--bg-primary);
}
.op-danger:hover {
  background: #fee2e2;
}
.conv-empty {
  font-size: 12px;
  color: var(--text-muted);
  text-align: center;
  padding: 20px 8px;
}
</style>
