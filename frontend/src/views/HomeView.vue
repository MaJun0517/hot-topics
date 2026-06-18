<template>
  <div class="container">
    <!-- 平台大标签 -->
    <PlatformTabs
      :platforms="platforms"
      :activeSlug="activeSlug"
      @select="onPlatformChange"
    />
    <!-- 当前平台名称 -->
    <div class="section-header" v-if="currentPlatform">
      <span class="section-icon">{{ currentPlatform.icon }}</span>
      <h2 class="section-title">{{ currentPlatform.name }} 热点</h2>
      <span class="section-count">Top {{ articles.length }}</span>
    </div>
    <!-- 文章列表 -->
    <ArticleList :articles="articles" />
    <div v-if="loading" class="loading">加载中...</div>
  </div>
</template>

<script setup>
import { ref, computed, onMounted } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { getPlatforms, getArticles } from '../api'
import PlatformTabs from '../components/PlatformTabs.vue'
import ArticleList from '../components/ArticleList.vue'

const route = useRoute()
const router = useRouter()

const platforms = ref([])
const articles = ref([])
const activeSlug = ref(route.query.platform || 'douyin')
const loading = ref(false)

const currentPlatform = computed(() =>
  platforms.value.find(p => p.slug === activeSlug.value) || null
)

onMounted(async () => {
  platforms.value = await getPlatforms()
  // 如果 URL 中没有平台参数，默认抖音
  if (!route.query.platform && platforms.value.length > 0) {
    activeSlug.value = 'douyin'
  }
  await fetchArticles()
})

async function fetchArticles() {
  loading.value = true
  try {
    const data = await getArticles({
      platform: activeSlug.value,
      ordering: '-heat_score',
      page_size: 5,
    })
    articles.value = data.results || []
  } finally {
    loading.value = false
  }
}

function onPlatformChange(slug) {
  activeSlug.value = slug
  router.replace({ query: { platform: slug } })
  fetchArticles()
}
</script>

<style scoped>
.section-header {
  display: flex;
  align-items: center;
  gap: 10px;
  margin-bottom: 16px;
  padding-bottom: 12px;
  border-bottom: 2px solid var(--border-color);
}
.section-icon {
  font-size: 24px;
}
.section-title {
  font-size: 20px;
  font-weight: 700;
  color: var(--text-primary);
  margin: 0;
}
.section-count {
  font-size: 12px;
  color: var(--text-muted);
  background: var(--bg-card);
  padding: 2px 10px;
  border-radius: 10px;
  margin-left: auto;
}
.loading {
  text-align: center;
  padding: 40px;
  color: var(--text-muted);
}
</style>
