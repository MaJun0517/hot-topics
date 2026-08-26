<template>
  <div class="platform-layout">
    <!-- 左栏：平台内容（列表式缩略图 + 无限滚动） -->
    <div class="main-col">
      <div v-if="error" class="error-msg">{{ error }}</div>
      <FeedGrid
        :articles="articles"
        :hasMore="hasMore"
        :loadingMore="loadingMore"
        @load-more="loadMore"
      />
      <div v-if="loading" class="loading">加载中...</div>
    </div>
    <!-- 右栏：AI 趋势解读 -->
    <div class="side-col">
      <TrendSidebar :platform="slug" />
    </div>
  </div>
</template>

<script setup>
import { ref, computed, watch, onMounted } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { getPlatforms, getArticles } from '../api'
import FeedGrid from '../components/FeedGrid.vue'
import TrendSidebar from '../components/TrendSidebar.vue'

const route = useRoute()
const router = useRouter()
const PAGE_SIZE = 10

const slug = computed(() => String(route.params.slug || ''))
const platforms = ref([])
const articles = ref([])
const loading = ref(false)
const loadingMore = ref(false)
const error = ref('')
const currentPage = ref(1)
const hasMore = ref(true)
const totalCount = ref(0)

const currentPlatform = computed(() =>
  platforms.value.find(p => p.slug === slug.value) || null
)

async function loadPlatforms() {
  try {
    platforms.value = await getPlatforms()
  } catch { /* 不阻塞 */ }
}

async function fetchArticles() {
  if (!slug.value) return
  loading.value = true
  error.value = ''
  try {
    const data = await getArticles({
      platform: slug.value,
      ordering: '-heat_score',
      page_size: PAGE_SIZE,
      page: 1,
    })
    articles.value = data.results || []
    totalCount.value = data.count || 0
    hasMore.value = !!data.next
    currentPage.value = 1
  } catch {
    error.value = '热点数据加载失败'
    articles.value = []
  } finally {
    loading.value = false
  }
}

async function loadMore() {
  if (loadingMore.value || !hasMore.value) return
  loadingMore.value = true
  try {
    const nextPage = currentPage.value + 1
    const data = await getArticles({
      platform: slug.value,
      ordering: '-heat_score',
      page_size: PAGE_SIZE,
      page: nextPage,
    })
    articles.value = [...articles.value, ...(data.results || [])]
    totalCount.value = data.count || 0
    hasMore.value = !!data.next
    currentPage.value = nextPage
  } catch {
    // 静默失败，保留已加载数据
  } finally {
    loadingMore.value = false
  }
}

onMounted(async () => {
  await loadPlatforms()
  fetchArticles()
})

watch(slug, fetchArticles)

// news 分类平台的内容在 NewsItem 表（资讯流），不在热榜 → 归入 /news 要闻页
watch(
  currentPlatform,
  p => {
    if (p?.category === 'news') router.replace('/news')
  },
  { immediate: true },
)
</script>

<style scoped>
.platform-layout {
  display: flex;
  gap: 24px;
  align-items: flex-start;
  max-width: 1600px;
  margin: 0 auto;
  padding: 0 24px;
}
.main-col {
  flex: 1;
  min-width: 0;
}
.side-col {
  flex: 0 0 280px;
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
@media (max-width: 900px) {
  .platform-layout {
    flex-direction: column;
  }
  .side-col {
    flex: 1 1 auto;
    width: 100%;
  }
}
</style>
