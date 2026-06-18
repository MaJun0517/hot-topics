<template>
  <article
    class="article-card"
    :style="cardStyle"
    @mouseenter="hover = true"
    @mouseleave="hover = false"
  >
    <div class="card-top-bar" :style="{ background: article.platform_color }"></div>
    <div class="card-body">
      <div class="card-meta">
        <span class="platform-badge" :style="{ background: article.platform_color }">
          {{ article.platform_icon }} {{ article.platform_name }}
        </span>
        <span class="heat-score" :style="{ color: article.platform_color }">
          🔥 {{ formatHeat(article.heat_score) }}热度
        </span>
      </div>
      <h3 class="card-title">
        <router-link :to="`/article/${article.id}`">
          {{ article.title }}
        </router-link>
      </h3>
      <p class="card-summary">{{ article.summary }}</p>
      <time class="card-time">{{ formatTime(article.published_at) }}</time>
    </div>
  </article>
</template>

<script setup>
import { ref, computed } from 'vue'

const props = defineProps({
  article: { type: Object, required: true },
})

const hover = ref(false)

const cardStyle = computed(() => ({
  borderTopColor: props.article.platform_color,
  boxShadow: hover.value
    ? 'var(--shadow-card-hover)'
    : 'var(--shadow-card)',
}))

function formatHeat(score) {
  if (score >= 10000) return (score / 10000).toFixed(0) + '万'
  return score.toString()
}

function formatTime(dateStr) {
  const date = new Date(dateStr)
  const now = new Date()
  const diff = now - date
  const minutes = Math.floor(diff / 60000)
  if (minutes < 60) return `${minutes}分钟前`
  const hours = Math.floor(minutes / 60)
  if (hours < 24) return `${hours}小时前`
  return date.toLocaleDateString('zh-CN')
}
</script>

<style scoped>
.article-card {
  background: var(--bg-card);
  border-radius: var(--radius-card);
  overflow: hidden;
  border-top: 3px solid;
  transition: box-shadow var(--transition), transform var(--transition);
}
.article-card:hover {
  transform: translateY(-2px);
}
.card-top-bar {
  height: 3px;
  margin-top: -3px;
}
.card-body {
  padding: 14px;
}
.card-meta {
  display: flex;
  align-items: center;
  gap: 8px;
  margin-bottom: 8px;
}
.platform-badge {
  color: #fff;
  font-size: 11px;
  padding: 2px 8px;
  border-radius: 10px;
}
.heat-score {
  font-size: 12px;
  font-weight: 600;
}
.card-title {
  font-size: 15px;
  font-weight: 700;
  line-height: 1.4;
  margin-bottom: 6px;
  color: var(--text-primary);
}
.card-title a:hover {
  text-decoration: underline;
}
.card-summary {
  font-size: 12px;
  color: var(--text-muted);
  line-height: 1.5;
  display: -webkit-box;
  -webkit-line-clamp: 2;
  -webkit-box-orient: vertical;
  overflow: hidden;
  margin-bottom: 8px;
}
.card-time {
  font-size: 11px;
  color: var(--text-muted);
}
</style>
