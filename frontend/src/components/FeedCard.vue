<template>
  <article
    class="feed-card"
    :style="{ borderTopColor: article.platform_color }"
    @mouseenter="hover = true"
    @mouseleave="hover = false"
  >
    <div class="feed-card-header">
      <span class="platform-tag" :style="{ background: article.platform_color }">
        {{ article.platform_icon }} {{ article.platform_name }}
      </span>
    </div>
    <h3 class="feed-card-title">
      <router-link :to="`/article/${article.id}`">
        {{ article.title }}
      </router-link>
    </h3>
    <p class="feed-card-summary" v-if="article.summary">{{ article.summary }}</p>
    <div class="ai-tags" v-if="article.ai_keywords?.length">
      <span class="ai-mini-tag" v-for="(kw, idx) in article.ai_keywords.slice(0, 4)" :key="idx">
        {{ kw }}
      </span>
      <span v-if="article.ai_sentiment" class="sentiment-dot" :class="'sentiment-' + article.ai_sentiment" />
    </div>
    <div class="feed-card-footer">
      <span class="heat" :style="{ color: article.platform_color }">
        🔥 {{ formatHeat(article.heat_score) }}
      </span>
      <time>{{ formatTime(article.published_at) }}</time>
    </div>
  </article>
</template>

<script setup>
import { ref } from 'vue'

defineProps({
  article: { type: Object, required: true },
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
.feed-card {
  background: var(--bg-card);
  border-radius: var(--radius-card);
  border-top: 4px solid;
  padding: 18px;
  transition: transform 0.2s, box-shadow 0.2s;
  box-shadow: var(--shadow-card);
  display: flex;
  flex-direction: column;
}
.feed-card:hover {
  transform: translateY(-2px);
  box-shadow: var(--shadow-card-hover);
}
.feed-card-header {
  margin-bottom: 10px;
}
.platform-tag {
  display: inline-block;
  color: #fff;
  font-size: 11px;
  padding: 2px 8px;
  border-radius: 8px;
  font-weight: 500;
}
.feed-card-title {
  font-size: 15px;
  font-weight: 700;
  line-height: 1.45;
  margin-bottom: 6px;
  color: var(--text-primary);
  flex: 1;
}
.feed-card-title a:hover {
  text-decoration: underline;
}
.feed-card-summary {
  font-size: 12.5px;
  color: var(--text-muted);
  line-height: 1.55;
  display: -webkit-box;
  -webkit-line-clamp: 2;
  -webkit-box-orient: vertical;
  overflow: hidden;
  margin-bottom: 10px;
}
.feed-card-footer {
  display: flex;
  align-items: center;
  gap: 12px;
  font-size: 12px;
  margin-top: auto;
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
