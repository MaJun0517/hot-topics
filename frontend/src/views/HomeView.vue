<template>
  <div class="container">
    <PlatformTabs
      :platforms="platforms"
      :activeSlug="activePlatform"
      @select="onPlatformChange"
    />
    <ArticleList :articles="articles" />
    <div v-if="loading" class="loading">加载中...</div>
  </div>
</template>

<script setup>
import { ref, onMounted } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { getPlatforms, getArticles } from '../api'
import PlatformTabs from '../components/PlatformTabs.vue'
import ArticleList from '../components/ArticleList.vue'

const route = useRoute()
const router = useRouter()

const platforms = ref([])
const articles = ref([])
const activePlatform = ref(route.query.platform || '')
const loading = ref(false)

onMounted(async () => {
  platforms.value = await getPlatforms()
  await fetchArticles()
})

async function fetchArticles() {
  loading.value = true
  try {
    const params = {}
    if (activePlatform.value) params.platform = activePlatform.value
    const data = await getArticles(params)
    articles.value = data.results || []
  } finally {
    loading.value = false
  }
}

function onPlatformChange(slug) {
  activePlatform.value = slug
  router.replace({ query: slug ? { platform: slug } : {} })
  fetchArticles()
}
</script>

<style scoped>
.loading {
  text-align: center;
  padding: 40px;
  color: var(--text-muted);
}
</style>
