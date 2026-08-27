<template>
  <Teleport to="body">
    <div
      ref="winEl"
      class="pm-win"
      :class="{ dragging }"
      :style="winStyle"
      @mousedown="store.bringToFront(modalId)"
    >
      <header class="pm-head" @mousedown="startDrag">
        <component :is="platformIcon(platform.slug)" :size="20" class="pm-icon" :style="{ color: platform.color }" />
        <span class="pm-name">{{ platform.name }} 热榜</span>
        <span class="pm-count">{{ items.length }} 条</span>
        <button class="pm-close" aria-label="关闭" @click="store.close(modalId)">✕</button>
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
  </Teleport>
</template>

<script setup>
import { ref, computed, nextTick, onMounted, onUnmounted } from 'vue'
import { usePlatformModal } from '../stores/platformModal'
import { getArticles, getAiAnalysis } from '../api'
import { platformIcon } from '../utils/platformIcons'

const props = defineProps({
  platform: { type: Object, required: true },
  modalId: { type: Number, required: true },
})
const store = usePlatformModal()

const items = ref([])
const loading = ref(false)
const analysis = ref(null)
const pos = ref({ x: 0, y: 0 })
const dragging = ref(false)
const winEl = ref(null)
const userMoved = ref(false)

// 初始位置：水平按 560 居中 + 级联偏移；垂直先粗略定位，随后 centerVertically 按实际高度精确居中
function initPos() {
  const vw = window.innerWidth, vh = window.innerHeight
  const w = Math.min(560, vw - 16)
  const baseX = Math.max(8, (vw - w) / 2)
  const n = (props.modalId - 1) % 6
  const x = Math.min(Math.max(8, baseX + n * 36), Math.max(8, vw - w - 8))
  pos.value = { x: Math.round(x), y: Math.round((vh - Math.min(vh * 0.6, 620)) / 2) }
}

// 按窗口实际高度垂直居中（内容加载后调用；用户拖动过则不再动它）
function centerVertically() {
  if (userMoved.value) return
  nextTick(() => {
    const el = winEl.value
    if (!el) return
    const h = el.offsetHeight
    const vh = window.innerHeight
    pos.value = { ...pos.value, y: Math.max(8, Math.round((vh - h) / 2)) }
  })
}

const modalZ = computed(() => store.modals.find(m => m.id === props.modalId)?.z || 30)
const winStyle = computed(() => ({
  left: pos.value.x + 'px',
  top: pos.value.y + 'px',
  zIndex: modalZ.value,
}))

// ---- 拖动（标题栏按住拖拽，夹在视口内） ----
let dragOffset = { x: 0, y: 0 }
function startDrag(e) {
  if (e.button !== 0 || e.target.closest('.pm-close')) return
  store.bringToFront(props.modalId)
  userMoved.value = true
  dragOffset = { x: e.clientX - pos.value.x, y: e.clientY - pos.value.y }
  dragging.value = true
  window.addEventListener('mousemove', onMove)
  window.addEventListener('mouseup', onUp)
}
function onMove(e) {
  const x = Math.min(Math.max(4, e.clientX - dragOffset.x), window.innerWidth - 120)
  const y = Math.min(Math.max(4, e.clientY - dragOffset.y), window.innerHeight - 48)
  pos.value = { x, y }
}
function onUp() {
  dragging.value = false
  window.removeEventListener('mousemove', onMove)
  window.removeEventListener('mouseup', onUp)
}
onUnmounted(onUp)

async function load() {
  if (!props.platform) return
  loading.value = true
  try {
    const [data, ai] = await Promise.all([
      getArticles({ platform: props.platform.slug, page_size: 100 }),
      getAiAnalysis().catch(() => null),
    ])
    items.value = data.results || []
    analysis.value = ai
  } catch {
    items.value = []
  } finally {
    loading.value = false
    centerVertically()
  }
}

// 该平台的 AI 分析摘要（来自最新分析快照 trend_insight.hot.per_platform，按平台名匹配）
const platformInsight = computed(() => {
  const per = analysis.value?.data?.trend_insight?.hot?.per_platform || {}
  return per[props.platform?.name] || ''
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
  store.close(props.modalId)
  // 无详情页：直接打开原文链接
  if (a.source_url) window.open(a.source_url, '_blank', 'noopener')
}

onMounted(() => {
  initPos()
  centerVertically()
  load()
})
</script>

<style scoped>
/* 可拖动窗口（多开）：fixed 定位，标题栏拖动 */
.pm-win {
  position: fixed;
  width: min(560px, 92vw);
  max-height: 72vh;
  display: flex;
  flex-direction: column;
  background: var(--bg-card);
  border: 1px solid var(--border-color);
  border-radius: 16px;
  box-shadow: 0 20px 50px rgba(0, 0, 0, 0.25);
  overflow: hidden;
  animation: pmIn 0.2s ease;
}
.pm-win.dragging {
  user-select: none;
  cursor: grabbing;
  box-shadow: 0 24px 60px rgba(0, 0, 0, 0.35);
}
@keyframes pmIn {
  from { opacity: 0; transform: translateY(8px) scale(0.98); }
  to { opacity: 1; transform: none; }
}
.pm-head {
  display: flex;
  align-items: center;
  gap: 8px;
  padding: 14px 18px;
  border-bottom: 1px solid var(--border-color);
  flex: none;
  cursor: move;
  user-select: none;
}
.pm-icon {
  display: inline-flex;
  flex: none;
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
</style>
