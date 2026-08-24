<template>
  <div class="article-list">
    <div v-if="articles.length === 0" class="empty">
      暂无热点数据
    </div>
    <div v-else class="list">
      <ArticleCard
        v-for="(article, idx) in visibleArticles"
        :key="article.id"
        :article="article"
        :rank="idx + 1"
      />
      <!-- 折叠切换按钮（超过 3 条时显示） -->
      <button
        v-if="articles.length > 3"
        class="expand-toggle"
        @click="expanded = !expanded"
      >
        <span>{{ expanded ? '收起' : `展开全部 ${articles.length} 条` }}</span>
        <span class="expand-arrow">{{ expanded ? '▲' : '▼' }}</span>
      </button>
    </div>
  </div>
</template>

<script setup>
import { ref, computed } from 'vue'
import ArticleCard from './ArticleCard.vue'

const props = defineProps({
  articles: { type: Array, required: true },
})

const expanded = ref(false)

const visibleArticles = computed(() =>
  expanded.value ? props.articles : props.articles.slice(0, 3)
)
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

/* ---- 展开/收起按钮 ---- */
.expand-toggle {
  display: flex;
  align-items: center;
  justify-content: center;
  gap: 6px;
  width: 100%;
  padding: 10px 0;
  background: none;
  border: none;
  color: var(--text-muted);
  font-size: 13px;
  cursor: pointer;
  transition: color 0.2s;
  user-select: none;
}
.expand-toggle:hover {
  color: var(--color-accent, #667eea);
}
.expand-arrow {
  font-size: 10px;
}
</style>
