<template>
  <div class="article-list">
    <div v-if="articles.length === 0" class="empty">
      暂无热点数据
    </div>
    <div v-else class="card-grid">
      <ArticleCard
        v-for="article in articles"
        :key="article.id"
        :article="article"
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
.card-grid {
  display: grid;
  grid-template-columns: repeat(2, 1fr);
  gap: 14px;
}
@media (max-width: 768px) {
  .card-grid {
    grid-template-columns: 1fr;
  }
}
.empty {
  text-align: center;
  padding: 60px 0;
  color: var(--text-muted);
  font-size: 15px;
}
</style>
