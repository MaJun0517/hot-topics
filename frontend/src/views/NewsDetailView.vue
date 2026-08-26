<template>
  <div class="news-detail">
    <div v-if="loading" class="loading">加载中...</div>

    <template v-else-if="item">
      <router-link to="/news" class="back-link">← 返回今日要闻</router-link>

      <article class="article">
        <header class="article-head">
          <div class="article-meta-row">
            <span class="src-badge">{{ item.source_name }}</span>
            <span v-if="item.category" class="cat-badge">{{ catLabel(item.category) }}</span>
            <span v-if="item.cluster_size > 1" class="cluster">🔁 {{ item.cluster_size }} 篇同题</span>
            <span v-if="item.ai_importance" class="imp" :class="{ hi: item.ai_importance >= 8 }">
              重要度 {{ item.ai_importance }}
            </span>
          </div>

          <h1 class="article-title">{{ item.title }}</h1>

          <div class="article-meta">
            <time>{{ fmtTime(item.published_at) }}</time>
            <a v-if="item.source_url" :href="item.source_url" target="_blank" rel="noopener" class="origin-link">查看原文 ↗</a>
          </div>
        </header>

        <div v-if="item.ai_summary" class="ai-summary">
          <span class="ai-tag">🤖 AI 摘要</span>
          <p>{{ item.ai_summary }}</p>
        </div>

        <!-- 正文：RSS 官方源 HTML 内容（可信源，v-html 渲染） -->
        <div class="article-content" v-html="item.content"></div>
      </article>
    </template>

    <div v-else class="not-found">资讯不存在</div>
  </div>
</template>

<script setup>
import { ref, onMounted } from 'vue'
import { useRoute } from 'vue-router'
import { getNewsDetail } from '../api'

const route = useRoute()
const item = ref(null)
const loading = ref(true)

function catLabel(c) {
  return ({ official: '🏛 官方', tech: '🔬 科技' })[c] || c
}
function fmtTime(s) {
  if (!s) return ''
  const d = new Date(s)
  const p = n => String(n).padStart(2, '0')
  return `${d.getFullYear()}-${p(d.getMonth() + 1)}-${p(d.getDate())} ${p(d.getHours())}:${p(d.getMinutes())}`
}

onMounted(async () => {
  try {
    item.value = await getNewsDetail(route.params.id)
  } catch {
    item.value = null
  } finally {
    loading.value = false
  }
})
</script>

<style scoped>
.news-detail {
  max-width: 780px;
  margin: 0 auto;
}
.back-link {
  display: inline-block;
  margin-bottom: 20px;
  font-size: 13px;
  color: var(--text-secondary);
}
.back-link:hover {
  color: var(--text-primary);
}
.article {
  background: var(--bg-card);
  border: 1px solid var(--border-color);
  border-radius: var(--radius-card);
  padding: 32px 36px;
}
.article-meta-row {
  display: flex;
  align-items: center;
  gap: 8px;
  margin-bottom: 14px;
  flex-wrap: wrap;
}
.src-badge {
  color: #fff;
  font-size: 12px;
  padding: 3px 10px;
  border-radius: 10px;
  background: var(--color-accent);
}
.cat-badge {
  font-size: 11px;
  padding: 2px 8px;
  border-radius: 10px;
  background: var(--bg-primary);
  color: var(--text-secondary);
}
.cluster {
  font-size: 11px;
  color: var(--color-ai);
}
.imp {
  font-size: 11px;
  padding: 2px 8px;
  border-radius: 10px;
  background: var(--bg-primary);
  color: var(--color-ai);
}
.imp.hi {
  background: #fef2f2;
  color: #dc2626;
}
.article-title {
  font-size: 24px;
  font-weight: 700;
  line-height: 1.45;
  color: var(--text-primary);
  margin-bottom: 12px;
}
.article-meta {
  display: flex;
  align-items: center;
  gap: 14px;
  font-size: 12px;
  color: var(--text-muted);
  padding-bottom: 16px;
  border-bottom: 1px solid var(--border-color);
  margin-bottom: 18px;
}
.origin-link {
  color: var(--color-accent);
}
.ai-summary {
  background: #f5f3ff;
  border: 1px solid #ede9fe;
  border-radius: 10px;
  padding: 14px 16px;
  margin-bottom: 20px;
}
.ai-tag {
  font-size: 11px;
  font-weight: 700;
  color: #6d28d9;
  display: block;
  margin-bottom: 6px;
}
.ai-summary p {
  font-size: 13.5px;
  line-height: 1.75;
  color: var(--text-secondary);
  margin: 0;
}
/* 正文 HTML 排版 */
.article-content {
  font-size: 15px;
  line-height: 1.9;
  color: var(--text-primary);
}
.article-content :deep(p) {
  margin: 0 0 16px;
}
.article-content :deep(img) {
  max-width: 100%;
  height: auto;
  border-radius: 8px;
  display: block;
  margin: 12px auto;
}
.article-content :deep(figure) {
  margin: 16px 0;
}
.article-content :deep(figcaption) {
  font-size: 12px;
  color: var(--text-muted);
  text-align: center;
  margin-top: 6px;
}
.article-content :deep(blockquote) {
  border-left: 3px solid var(--color-accent);
  padding-left: 14px;
  color: var(--text-secondary);
  margin: 16px 0;
}
.article-content :deep(h1),
.article-content :deep(h2),
.article-content :deep(h3) {
  margin: 20px 0 10px;
  font-size: 18px;
  line-height: 1.5;
}
.article-content :deep(a) {
  color: var(--color-accent);
}
.loading,
.not-found {
  text-align: center;
  padding: 80px 0;
  color: var(--text-muted);
  font-size: 15px;
}
@media (max-width: 640px) {
  .article {
    padding: 20px;
  }
}
</style>
