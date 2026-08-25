<template>
  <aside class="sidebar">
    <div class="sidebar-head">
      <span class="sidebar-title">会话</span>
      <button class="btn-new" :disabled="creating" @click="handleCreate">
        {{ creating ? '…' : '＋ 新建' }}
      </button>
    </div>
    <div class="conv-list">
      <div
        v-for="c in conversations"
        :key="c.id"
        class="conv-item"
        :class="{ active: c.id === currentId }"
        @click="$emit('select', c)"
        @dblclick="startRename(c)"
      >
        <span class="conv-title">{{ c.title }}</span>
        <span class="conv-ops">
          <button class="op" title="重命名" @click.stop="startRename(c)">✏️</button>
          <button class="op op-danger" title="删除" @click.stop="handleDelete(c)">🗑</button>
        </span>
      </div>
      <div v-if="conversations.length === 0 && !loading" class="conv-empty">
        还没有会话，点「新建」开始
      </div>
    </div>
  </aside>
</template>

<script setup>
import { ref } from 'vue'

const props = defineProps({
  conversations: { type: Array, default: () => [] },
  currentId: { type: Number, default: null },
  loading: { type: Boolean, default: false },
})

const emit = defineEmits(['select', 'create', 'rename', 'delete'])

const creating = ref(false)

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
