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
      <h2 class="section-title">
        {{ currentPlatform.name }}
        {{ isRanked ? '热榜' : '热门内容' }}
      </h2>
      <span class="section-count">{{ articles.length }} 条</span>
    </div>
    <!-- 错误提示 -->
    <div v-if="error" class="error-msg">{{ error }}</div>
    <!-- 排行榜模式：有明确热榜的平台（抖音、微博等） -->
    <ArticleList v-else-if="isRanked" :articles="articles" />
    <!-- 信息流模式：无明确热榜的平台（小红书、头条等） -->
    <FeedGrid v-else :articles="articles" />
    <div v-if="loading" class="loading">加载中...</div>
  </div>
</template>

<script setup>
import { ref, computed, onMounted } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { getPlatforms, getArticles } from '../api'
import PlatformTabs from '../components/PlatformTabs.vue'
import ArticleList from '../components/ArticleList.vue'
import FeedGrid from '../components/FeedGrid.vue'

const route = useRoute()
const router = useRouter()

const platforms = ref([])
const articles = ref([])
const activeSlug = ref(route.query.platform || 'douyin')
const loading = ref(false)
const error = ref('')

const currentPlatform = computed(() =>
  platforms.value.find(p => p.slug === activeSlug.value) || null
)

const isRanked = computed(() =>
  currentPlatform.value?.display_type === 'ranked'
)

onMounted(async () => {
  try {
    platforms.value = await getPlatforms()
    if (!route.query.platform && platforms.value.length > 0) {
      activeSlug.value = 'douyin'
    }
    await fetchArticles()
  } catch {
    error.value = '加载失败，请检查网络后刷新页面'
  }
})

async function fetchArticles() {
  loading.value = true
  error.value = ''
  try {
    const data = await getArticles({
      platform: activeSlug.value,
      ordering: '-heat_score',
      page_size: 5,
    })
    articles.value = data.results || []
  } catch {
    error.value = '热点数据加载失败'
    articles.value = []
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
.error-msg {
  text-align: center;
  padding: 40px;
  color: #e94560;
  font-size: 14px;
}
.loading {
  text-align: center;
  padding: 40px;
  color: var(--text-muted);
}
</style>
