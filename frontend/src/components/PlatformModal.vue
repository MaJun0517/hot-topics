<template>
  <Teleport to="body">
    <Transition name="pm-fade">
      <div v-if="store.isOpen && platform" class="pm-overlay" @click.self="store.close()">
        <div class="pm-modal">
          <header class="pm-head">
            <span class="pm-icon">{{ platform.icon }}</span>
            <span class="pm-name">{{ platform.name }} 热榜</span>
            <span class="pm-count">{{ items.length }} 条</span>
            <button class="pm-close" aria-label="关闭" @click="store.close()">✕</button>
          </header>

          <!-- 该平台 AI 分析（顶部紧凑卡片） -->
          <div v-if="platformInsight" class="pm-insight">
            <span class="pm-insight-label">🤖 AI 分析</span>
            <p class="pm-insight-text">{{ platformInsight }}</p>
          </div>

          <div v-if="loading" class="pm-state">加载中...</div>
          <ol v-else-if="items.length" class="pm-list">
            <li v-for="(a, i) in items" :key="a.id" class="pm-row" :class="{ pin: a.is_pinned }" @click="goArticle(a)">
              <span v-if="!a.is_pinned" class="pm-rank" :class="{ top: displayRank(items, a, i) <= 3 }">{{ displayRank(items, a, i) }}</span>
              <span class="pm-badge" :class="a.is_pinned ? 'pin' : { hot5: a.hot_level >= 5, hot3: a.hot_level >= 3 }">{{ a.is_pinned ? '置顶' : a.hot_level >= 5 ? '爆' : a.hot_level >= 3 ? '热' : '' }}</span>
              <span class="pm-title">{{ a.title }}</span>
              <span class="pm-heat">{{ a.is_pinned ? '—' : '🔥 ' + fmtHeat(a.heat_score) }}</span>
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
import { usePlatformModal } from '../stores/platformModal'
import { getArticles, getAiAnalysis } from '../api'

const store = usePlatformModal()

const platform = computed(() => store.platform)
const items = ref([])
const loading = ref(false)
const analysis = ref(null)

async function load() {
  if (!platform.value) return
  loading.value = true
  try {
    const [data, ai] = await Promise.all([
      getArticles({ platform: platform.value.slug, page_size: 100 }),
      getAiAnalysis().catch(() => null),
    ])
    items.value = data.results || []
    analysis.value = ai
  } catch {
    items.value = []
  } finally {
    loading.value = false
  }
}

watch(() => store.isOpen, (isOpen) => {
  if (isOpen) {
    items.value = []
    analysis.value = null
    load()
  }
})

// 该平台的 AI 分析摘要（来自最新分析快照 trend_insight.hot.per_platform，按平台名匹配）
const platformInsight = computed(() => {
  const per = analysis.value?.data?.trend_insight?.hot?.per_platform || {}
  return per[platform.value?.name] || ''
})

function fmtHeat(h) {
  if (h == null) return '—'
  return h >= 10000 ? (h / 10000).toFixed(1) + '万' : String(h)
}
// 置顶项不计名次：非置顶条目按热度从 1 开始编号
function displayRank(list, a, i) {
  if (a.is_pinned) return ''
  let r = 1
  for (let j = 0; j < i; j++) if (!(list[j] && list[j].is_pinned)) r++
  return r
}
function goArticle(a) {
  store.close()
  // 无详情页：直接打开原文链接
  if (a.source_url) window.open(a.source_url, '_blank', 'noopener')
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

/* 标准矩形弹窗 */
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
  font-size: 20px;
}
.pm-name {
  flex: 1;
  font-size: 18px;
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

/* AI 分析：顶部紧凑卡片 */
.pm-insight {
  flex: none;
  margin: 12px 14px 0;
  padding: 12px 14px;
  background: var(--bg-primary);
  border: 1px solid var(--border-color);
  border-left: 3px solid var(--color-accent);
  border-radius: 10px;
}
.pm-insight-label {
  display: block;
  font-size: 12px;
  font-weight: 700;
  color: var(--color-accent);
  margin-bottom: 6px;
}
.pm-insight-text {
  margin: 0;
  font-size: 14px;
  line-height: 1.8;
  color: var(--text-secondary);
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
  padding: 12px 18px;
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
  font-size: 14px;
  font-weight: 700;
  background: var(--bg-primary);
  color: var(--text-muted);
}
.pm-rank.top {
  background: #fef2f2;
  color: #dc2626;
}
.pm-badge {
  flex: none;
  width: 16px;
  height: 16px;
  border-radius: 4px;
  font-size: 11px;
  font-weight: 700;
  display: flex;
  align-items: center;
  justify-content: center;
}
.pm-badge.hot5 {
  background: #fef2f2;
  color: #dc2626;
}
.pm-badge.hot3 {
  background: #eff6ff;
  color: #2563eb;
}
.pm-badge.pin {
  width: auto;
  padding: 0 6px;
  height: 18px;
  border-radius: 4px;
  background: #f59e0b;
  color: #fff;
}
.pm-row.pin .pm-title {
  font-size: 16px;
  font-weight: 600;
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
.pm-heat {
  flex: none;
  font-size: 14px;
  font-weight: 600;
  color: var(--color-heat);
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
