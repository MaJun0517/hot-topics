<template>
  <article class="feed-row" @click="go">
    <div class="feed-thumb" :style="thumbStyle">
      <img
        v-if="img && !imgBroken"
        :src="img"
        :alt="article.title"
        loading="lazy"
        @error="imgBroken = true"
      />
      <span v-else class="thumb-fallback">{{ article.platform_icon }}</span>
    </div>
    <div class="feed-body">
      <h3 class="feed-title">{{ article.title }}</h3>
      <p v-if="article.summary" class="feed-summary">{{ article.summary }}</p>
      <div class="feed-meta">
        <span class="tag" :style="tagStyle">{{ article.platform_icon }} {{ article.platform_name }}</span>
        <span class="heat">🔥 {{ fmtHeat(article.heat_score) }}</span>
        <span v-for="kw in (article.ai_keywords || []).slice(0, 3)" :key="kw" class="kw">#{{ kw }}</span>
      </div>
    </div>
  </article>
</template>

<script setup>
import { ref, computed } from 'vue'
import { useRouter } from 'vue-router'

const props = defineProps({
  article: { type: Object, required: true },
})

const router = useRouter()
const imgBroken = ref(false)

const img = computed(() => props.article.cover_image || '')
const color = computed(() => props.article.platform_color || '#2563eb')

const thumbStyle = computed(() => ({
  background: `linear-gradient(135deg, ${color.value}, ${color.value}88)`,
}))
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
  gap: 14px;
  padding: 14px 16px;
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
.feed-thumb {
  flex: none;
  width: 104px;
  height: 76px;
  border-radius: 8px;
  overflow: hidden;
  display: flex;
  align-items: center;
  justify-content: center;
  color: #fff;
}
.feed-thumb img {
  width: 100%;
  height: 100%;
  object-fit: cover;
  display: block;
}
.thumb-fallback {
  font-size: 20px;
  opacity: 0.9;
}
.feed-body {
  flex: 1;
  min-width: 0;
}
.feed-title {
  font-size: 15px;
  font-weight: 700;
  line-height: 1.5;
  color: var(--text-primary);
  display: -webkit-box;
  -webkit-line-clamp: 2;
  -webkit-box-orient: vertical;
  overflow: hidden;
}
.feed-summary {
  font-size: 13px;
  color: var(--text-secondary);
  line-height: 1.7;
  margin: 5px 0 8px;
  display: -webkit-box;
  -webkit-line-clamp: 3;
  -webkit-box-orient: vertical;
  overflow: hidden;
}
.feed-meta {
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
