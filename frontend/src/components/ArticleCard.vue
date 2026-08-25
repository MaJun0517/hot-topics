<template>
  <article
    class="article-card"
    :style="{ borderLeftColor: article.platform_color }"
    @mouseenter="hover = true"
    @mouseleave="hover = false"
  >
    <div class="card-rank" :style="{ color: article.platform_color }">
      #{{ rank }}
    </div>
    <div class="card-content">
      <h3 class="card-title">
        <router-link :to="`/article/${article.id}`">
          {{ article.title }}
        </router-link>
        <span v-if="article.hot_level === 5" class="hot-badge hot-burst">💥 爆</span>
        <span v-else-if="article.hot_level === 3" class="hot-badge hot-hot">🔥 热</span>
      </h3>
      <p class="card-summary" v-if="article.summary">{{ article.summary }}</p>
      <div class="ai-tags" v-if="article.ai_keywords?.length">
        <span class="ai-mini-tag" v-for="(kw, idx) in article.ai_keywords.slice(0, 4)" :key="idx">
          {{ kw }}
        </span>
        <span v-if="article.ai_sentiment" class="sentiment-dot" :class="'sentiment-' + article.ai_sentiment" />
      </div>
      <div class="card-footer">
        <span class="heat" :style="{ color: article.platform_color }">
          🔥 {{ formatHeat(article.heat_score) }}
        </span>
        <time>{{ formatTime(article.published_at) }}</time>
      </div>
    </div>
  </article>
</template>

<script setup>
import { ref } from 'vue'

defineProps({
  article: { type: Object, required: true },
  rank: { type: Number, default: 0 },
})

const hover = ref(false)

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
  display: flex;
  align-items: flex-start;
  gap: 14px;
  background: var(--bg-card);
  border-radius: 10px;
  border-left: 4px solid;
  padding: 16px;
  transition: box-shadow 0.2s, transform 0.2s;
  box-shadow: var(--shadow-card);
}
.article-card:hover {
  transform: translateX(4px);
  box-shadow: var(--shadow-card-hover);
}
.card-rank {
  font-size: 22px;
  font-weight: 800;
  min-width: 32px;
  text-align: center;
  line-height: 1;
  padding-top: 2px;
}
.card-content {
  flex: 1;
  min-width: 0;
}
.card-title {
  font-size: 15px;
  font-weight: 700;
  line-height: 1.4;
  margin-bottom: 4px;
  color: var(--text-primary);
}
.hot-badge {
  font-size: 11px;
  padding: 1px 7px;
  border-radius: 8px;
  margin-left: 6px;
  vertical-align: 2px;
  font-weight: 600;
}
.hot-burst {
  background: #fef2f2;
  color: #dc2626;
  border: 1px solid #fecaca;
}
.hot-hot {
  background: #fff7ed;
  color: #ea580c;
  border: 1px solid #fed7aa;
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
.card-footer {
  display: flex;
  align-items: center;
  gap: 14px;
  font-size: 12px;
}
.heat {
  font-weight: 600;
}
time {
  color: var(--text-muted);
}
.ai-tags {
  display: flex;
  align-items: center;
  flex-wrap: wrap;
  gap: 4px;
  margin-bottom: 8px;
}
.ai-mini-tag {
  font-size: 10px;
  padding: 1px 7px;
  border-radius: 8px;
  background: var(--bg-primary);
  color: var(--text-muted);
  border: 1px solid var(--border-color);
}
.sentiment-dot {
  width: 8px;
  height: 8px;
  border-radius: 50%;
  margin-left: 2px;
}
.sentiment-dot.sentiment-positive {
  background: #4caf50;
}
.sentiment-dot.sentiment-negative {
  background: #f44336;
}
.sentiment-dot.sentiment-neutral {
  background: #9e9e9e;
}
</style>
