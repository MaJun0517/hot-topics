<template>
  <article class="feed-row" @click="go">
    <h3 class="feed-title">{{ article.title }}</h3>
    <div class="feed-meta">
      <span class="tag" :style="tagStyle">{{ article.platform_icon }} {{ article.platform_name }}</span>
      <span class="heat">🔥 {{ fmtHeat(article.heat_score) }}</span>
      <span v-for="kw in (article.ai_keywords || []).slice(0, 3)" :key="kw" class="kw">#{{ kw }}</span>
    </div>
  </article>
</template>

<script setup>
import { computed } from 'vue'
import { useRouter } from 'vue-router'

const props = defineProps({
  article: { type: Object, required: true },
})

const router = useRouter()

const color = computed(() => props.article.platform_color || '#2563eb')
const tagStyle = computed(() => ({ borderColor: color.value + '40', color: color.value }))

function fmtHeat(h) {
  if (h == null) return '—'
  return h >= 10000 ? (h / 10000).toFixed(1) + '万' : String(h)
}
function go() {
  router.push(`/article/${props.article.id}`)
}
</script>

<style scoped>
.feed-row {
  display: flex;
  align-items: center;
  gap: 12px;
  padding: 12px 16px;
  border-bottom: 1px solid var(--border-color);
  cursor: pointer;
  transition: background 0.2s ease, transform 0.2s ease;
  animation: feedIn 0.25s ease;
}
.feed-row:hover {
  background: var(--bg-card-hover);
  transform: translateY(-2px);
}
.feed-row:active {
  transform: scale(0.98);
}
.feed-row:last-child {
  border-bottom: none;
}
.feed-title {
  flex: 1;
  min-width: 0;
  font-size: 14px;
  font-weight: 600;
  line-height: 1.5;
  color: var(--text-primary);
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}
.feed-meta {
  flex: none;
  display: flex;
  align-items: center;
  gap: 8px;
  font-size: 11px;
}
.tag {
  padding: 1px 8px;
  border-radius: 8px;
  border: 1px solid;
  font-weight: 500;
}
.heat {
  color: var(--color-heat);
  font-weight: 700;
}
.kw {
  color: var(--text-muted);
}
</style>
