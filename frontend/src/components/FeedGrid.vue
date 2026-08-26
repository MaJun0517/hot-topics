<template>
  <div class="feed-grid">
    <div v-if="articles.length === 0" class="empty">
      暂无热点数据
    </div>
    <div v-else class="grid">
      <FeedCard
        v-for="article in articles"
        :key="article.id"
        :article="article"
      />
    </div>
    <!-- 无限滚动哨兵：可见时触发加载更多 -->
    <div
      v-if="hasMore"
      ref="sentinelRef"
      class="sentinel"
    >
      <span v-if="loadingMore" class="sentinel-loading">加载中...</span>
      <span v-else class="sentinel-hint">下拉加载更多</span>
    </div>
  </div>
</template>

<script setup>
import { ref, watch, onMounted, onBeforeUnmount } from 'vue'
import FeedCard from './FeedCard.vue'

const props = defineProps({
  articles: { type: Array, required: true },
  hasMore: { type: Boolean, default: false },
  loadingMore: { type: Boolean, default: false },
})

const emit = defineEmits(['load-more'])

const sentinelRef = ref(null)
let observer = null

onMounted(() => {
  if (!window.IntersectionObserver) return
  observer = new IntersectionObserver((entries) => {
    if (entries[0]?.isIntersecting && props.hasMore && !props.loadingMore) {
      emit('load-more')
    }
  }, { rootMargin: '200px' })
  // 等 DOM 渲染后观察哨兵
  watch(sentinelRef, (el) => {
    if (el) observer.observe(el)
  }, { immediate: true })
})

onBeforeUnmount(() => {
  if (observer) observer.disconnect()
})
</script>

<style scoped>
.grid {
  display: block;
  border: 1px solid var(--border-color);
  border-radius: var(--radius-card);
  background: var(--bg-card);
  overflow: hidden;
}
.empty {
  text-align: center;
  padding: 60px 0;
  color: var(--text-muted);
  font-size: 15px;
}

/* ---- 无限滚动哨兵 ---- */
.sentinel {
  grid-column: 1 / -1;
  text-align: center;
  padding: 20px 0;
  font-size: 12px;
  color: var(--text-muted);
}
.sentinel-loading {
  animation: pulse 1s ease-in-out infinite;
}
@keyframes pulse {
  0%, 100% { opacity: 0.4; }
  50% { opacity: 1; }
}

@media (max-width: 640px) {
  .grid {
    grid-template-columns: 1fr;
  }
}
</style>
