<template>
  <div class="home-layout">
    <!-- 左栏：主要内容 -->
    <div class="main-col">
      <!-- 上升话题 -->
      <RisingTopics />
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
        <span class="section-count">{{ totalCount }} 条</span>
      </div>
      <!-- 错误提示 -->
      <div v-if="error" class="error-msg">{{ error }}</div>
      <!-- 排行榜模式（前 3 可见，其余折叠展开） -->
      <ArticleList v-else-if="isRanked" :articles="articles" />
      <!-- 信息流模式（10 条起 + 无限滚动） -->
      <FeedGrid
        v-else
        :articles="articles"
        :hasMore="hasMore"
        :loadingMore="loadingMore"
        @load-more="loadMore"
      />
      <div v-if="loading" class="loading">加载中...</div>
    </div>
    <!-- 右栏：AI 趋势解读 -->
    <div class="side-col">
      <TrendSidebar :platform="activeSlug" />
    </div>
  </div>
</template>

<script setup>
import { ref, computed, onMounted } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { getPlatforms, getArticles } from '../api'
import PlatformTabs from '../components/PlatformTabs.vue'
import ArticleList from '../components/ArticleList.vue'
import FeedGrid from '../components/FeedGrid.vue'
import TrendSidebar from '../components/TrendSidebar.vue'
import RisingTopics from '../components/RisingTopics.vue'

const route = useRoute()
const router = useRouter()

const PAGE_SIZE = 10

const platforms = ref([])
const articles = ref([])
const activeSlug = ref(route.query.platform || '')
const loading = ref(false)
const loadingMore = ref(false)
const error = ref('')
const currentPage = ref(1)
const hasMore = ref(true)
const totalCount = ref(0)

const currentPlatform = computed(() =>
  platforms.value.find(p => p.slug === activeSlug.value) || null
)

const isRanked = computed(() =>
  currentPlatform.value?.display_type === 'ranked'
)

onMounted(async () => {
  try {
    platforms.value = await getPlatforms()
    // 默认平台取第一个启用平台，不再硬编码
    if (!activeSlug.value && platforms.value.length > 0) {
      activeSlug.value = platforms.value[0].slug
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
      platform: activeSlug.value,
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

function onPlatformChange(slug) {
  activeSlug.value = slug
  router.replace({ query: { platform: slug } })
  // 重置分页状态
  currentPage.value = 1
  hasMore.value = true
  totalCount.value = 0
  fetchArticles()
}
</script>

<style scoped>
.home-layout {
  display: flex;
  gap: 24px;
  align-items: flex-start;
  max-width: 1100px;
  margin: 0 auto;
  padding: 0 20px;
}
.main-col {
  flex: 1;
  min-width: 0;
}
.side-col {
  flex: 0 0 280px;
}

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

@media (max-width: 900px) {
  .home-layout {
    flex-direction: column;
  }
  .side-col {
    flex: 1 1 auto;
    width: 100%;
  }
}
</style>
