<template>
  <Teleport to="body">
    <Transition name="pm-fade">
      <div v-if="store.isOpen && source" class="pm-overlay" @click.self="store.close()">
        <div class="pm-modal">
          <header class="pm-head">
            <span class="pm-icon"><Newspaper :size="18" /></span>
            <span class="pm-name">{{ source.source_name }} 新闻</span>
            <span class="pm-count">{{ items.length }} 条</span>
            <button class="pm-close" aria-label="关闭" @click="store.close()">✕</button>
          </header>

          <div v-if="loading" class="pm-state">加载中...</div>
          <ol v-else-if="items.length" class="pm-list">
            <li v-for="(n, i) in items" :key="n.id" class="pm-row" @click="goDetail(n)">
              <span class="pm-rank" :class="{ top: i < 3 }">{{ i + 1 }}</span>
              <span class="pm-title">{{ n.title }}</span>
              <span class="pm-time">{{ timeAgo(n.published_at) }}</span>
            </li>
          </ol>
          <div v-else class="pm-state">暂无数据</div>
        </div>
      </div>
    </Transition>
  </Teleport>
</template>

<script setup>
import { ref, computed, watch } from 'vue'
import { useRouter } from 'vue-router'
import { Newspaper } from 'lucide-vue-next'
import { useNewsModal } from '../stores/newsModal'
import { getNews } from '../api'

const store = useNewsModal()
const router = useRouter()

const source = computed(() => store.source)
const items = ref([])
const loading = ref(false)

async function load() {
  if (!source.value) return
  loading.value = true
  try {
    const data = await getNews({
      source: source.value.source_name,
      ordering: '-published_at',
      page_size: 50,
    })
    items.value = data.results || []
  } catch {
    items.value = []
  } finally {
    loading.value = false
  }
}

watch(() => store.isOpen, (isOpen) => {
  if (isOpen) {
    items.value = []
    load()
  }
})

function timeAgo(ts) {
  if (!ts) return ''
  const diff = Date.now() - new Date(ts).getTime()
  const min = Math.floor(diff / 60000)
  if (min < 1) return '刚刚'
  if (min < 60) return `${min} 分钟前`
  const hr = Math.floor(min / 60)
  if (hr < 24) return `${hr} 小时前`
  return `${Math.floor(hr / 24)} 天前`
}
function goDetail(n) {
  store.close()
  router.push(`/news/${n.id}`)
}
</script>

<style scoped>
.pm-overlay {
  position: fixed;
  inset: 0;
  background: rgba(15, 23, 42, 0.45);
  display: flex;
  align-items: center;
  justify-content: center;
  z-index: 100;
  padding: 24px;
}
.pm-modal {
  width: min(560px, 92vw);
  max-height: 82vh;
  display: flex;
  flex-direction: column;
  background: var(--bg-card);
  border: 1px solid var(--border-color);
  border-radius: 16px;
  box-shadow: 0 20px 50px rgba(0, 0, 0, 0.25);
  overflow: hidden;
}
.pm-head {
  display: flex;
  align-items: center;
  gap: 8px;
  padding: 14px 18px;
  border-bottom: 1px solid var(--border-color);
  flex: none;
}
.pm-icon {
  display: inline-flex;
  flex: none;
}
.pm-name {
  flex: 1;
  font-size: 17px;
  font-weight: 700;
  color: var(--text-primary);
}
.pm-count {
  font-size: 13px;
  color: var(--text-muted);
}
.pm-close {
  width: 28px;
  height: 28px;
  border-radius: 8px;
  display: flex;
  align-items: center;
  justify-content: center;
  color: var(--text-muted);
  font-size: 15px;
  transition: background 0.15s;
}
.pm-close:hover {
  background: var(--bg-card-hover);
  color: var(--text-primary);
}
.pm-list {
  list-style: none;
  padding: 0;
  margin: 0;
  overflow-y: auto;
}
.pm-row {
  display: flex;
  align-items: center;
  gap: 12px;
  padding: 11px 18px;
  border-bottom: 1px solid var(--border-color);
  cursor: pointer;
  transition: background 0.15s;
}
.pm-row:last-child {
  border-bottom: none;
}
.pm-row:hover {
  background: var(--bg-card-hover);
}
.pm-rank {
  flex: none;
  width: 24px;
  height: 24px;
  border-radius: 6px;
  display: flex;
  align-items: center;
  justify-content: center;
  font-size: 13px;
  font-weight: 700;
  background: var(--bg-primary);
  color: var(--text-muted);
}
.pm-rank.top {
  background: #fef2f2;
  color: #dc2626;
}
.pm-title {
  flex: 1;
  min-width: 0;
  font-size: 15px;
  color: var(--text-primary);
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}
.pm-row:hover .pm-title {
  color: var(--color-accent);
}
.pm-time {
  flex: none;
  font-size: 12px;
  color: var(--text-muted);
}
.pm-state {
  text-align: center;
  padding: 48px 0;
  color: var(--text-muted);
  font-size: 14px;
}

.pm-fade-enter-active,
.pm-fade-leave-active {
  transition: opacity 0.2s ease;
}
.pm-fade-enter-active .pm-modal,
.pm-fade-leave-active .pm-modal {
  transition: transform 0.2s ease;
}
.pm-fade-enter-from,
.pm-fade-leave-to {
  opacity: 0;
}
.pm-fade-enter-from .pm-modal,
.pm-fade-leave-to .pm-modal {
  transform: scale(0.96);
}
</style>
