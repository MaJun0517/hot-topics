<template>
  <div class="article-list">
    <div v-if="articles.length === 0" class="empty">
      暂无热点数据
    </div>
    <div v-else class="list">
      <ArticleCard
        v-for="(article, idx) in articles"
        :key="article.id"
        :article="article"
        :rank="idx + 1"
      />
    </div>
  </div>
</template>

<script setup>
import ArticleCard from './ArticleCard.vue'

defineProps({
  articles: { type: Array, required: true },
})
</script>

<style scoped>
.list {
  display: flex;
  flex-direction: column;
  gap: 10px;
}
.empty {
  text-align: center;
  padding: 60px 0;
  color: var(--text-muted);
  font-size: 15px;
}
</style>
