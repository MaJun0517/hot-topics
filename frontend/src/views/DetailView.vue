<template>
  <div class="container detail-page">
    <div v-if="loading" class="loading">加载中...</div>
    <template v-else-if="article">
      <router-link to="/" class="back-link">← 返回首页</router-link>
      <article class="detail-card">
        <div class="detail-header">
          <span class="platform-badge" :style="{ background: article.platform_color }">
            {{ article.platform_icon }} {{ article.platform_name }}
          </span>
          <span class="heat" :style="{ color: article.platform_color }">
            🔥 {{ article.heat_score >= 10000 ? (article.heat_score / 10000).toFixed(0) + '万' : article.heat_score }}热度
          </span>
        </div>
        <h1 class="detail-title">{{ article.title }}</h1>
        <time class="detail-time">{{ new Date(article.published_at).toLocaleString('zh-CN') }}</time>
        <div class="detail-summary">{{ article.summary }}</div>
        <a
          v-if="article.source_url"
          :href="article.source_url"
          target="_blank"
          rel="noopener"
          class="source-link"
        >
          查看原文 →
        </a>
      </article>
    </template>
    <div v-else class="not-found">文章不存在</div>
  </div>
</template>

<script setup>
import { ref, onMounted } from 'vue'
import { useRoute } from 'vue-router'
import { getArticle } from '../api'

const route = useRoute()
const article = ref(null)
const loading = ref(true)

onMounted(async () => {
  try {
    article.value = await getArticle(route.params.id)
  } catch {
    article.value = null
  } finally {
    loading.value = false
  }
})
</script>

<style scoped>
.detail-page {
  max-width: 780px;
}
.back-link {
  display: inline-block;
  margin-bottom: 20px;
  font-size: 14px;
  color: var(--text-secondary);
}
.back-link:hover {
  color: var(--text-primary);
}
.detail-card {
  background: var(--bg-card);
  border-radius: var(--radius-card);
  padding: 28px;
  box-shadow: var(--shadow-card);
}
.detail-header {
  display: flex;
  align-items: center;
  gap: 12px;
  margin-bottom: 16px;
}
.platform-badge {
  color: #fff;
  font-size: 12px;
  padding: 3px 10px;
  border-radius: 10px;
}
.heat {
  font-size: 13px;
  font-weight: 600;
}
.detail-title {
  font-size: 24px;
  font-weight: 700;
  line-height: 1.4;
  color: var(--text-primary);
  margin-bottom: 12px;
}
.detail-time {
  font-size: 13px;
  color: var(--text-muted);
  display: block;
  margin-bottom: 20px;
}
.detail-summary {
  font-size: 15px;
  line-height: 1.8;
  color: var(--text-secondary);
  margin-bottom: 24px;
}
.source-link {
  display: inline-block;
  color: var(--tab-active-bg);
  font-size: 14px;
  font-weight: 500;
  padding: 8px 16px;
  border: 1px solid var(--border-color);
  border-radius: 8px;
  transition: all 0.2s;
}
.source-link:hover {
  border-color: var(--tab-active-bg);
}
.loading, .not-found {
  text-align: center;
  padding: 80px 0;
  color: var(--text-muted);
  font-size: 15px;
}
</style>
