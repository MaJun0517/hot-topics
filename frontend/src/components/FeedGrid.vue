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
  </div>
</template>

<script setup>
import FeedCard from './FeedCard.vue'

defineProps({
  articles: { type: Array, required: true },
})
</script>

<style scoped>
.grid {
  display: grid;
  grid-template-columns: repeat(2, 1fr);
  gap: 14px;
}
.empty {
  text-align: center;
  padding: 60px 0;
  color: var(--text-muted);
  font-size: 15px;
}

@media (max-width: 640px) {
  .grid {
    grid-template-columns: 1fr;
  }
}
</style>
