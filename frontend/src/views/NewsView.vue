<template>
  <div class="news-page">
    <!-- 今日要闻（官方 + 科技） -->
    <section class="home-section">
      <div class="section-head">
        <h3 class="section-title">📰 今日要闻</h3>
      </div>
      <div v-if="digestHasItems" class="digest-blocks">
        <div v-for="blk in digestBlocks" :key="blk.key" v-show="blk.items.length" class="digest-block">
          <h4 class="digest-block-title">{{ blk.title }}</h4>
          <div class="digest-list">
            <div v-for="(n, i) in blk.items" :key="n.id" class="digest-card">
              <span class="digest-rank" :class="{ top: i < 3 }">{{ i + 1 }}</span>
              <div class="digest-body">
                <div class="digest-title-row">
                  <a :href="n.source_url" target="_blank" rel="noopener" class="digest-title">{{ n.title }}</a>
                  <span class="digest-src">{{ n.source_name }}</span>
                  <span v-if="n.cluster_size > 1" class="digest-cluster">{{ n.cluster_size }}篇同题</span>
                </div>
                <p v-if="n.ai_summary" class="digest-summary">{{ n.ai_summary }}</p>
              </div>
              <span class="digest-imp" :class="{ hi: n.ai_importance >= 8 }">{{ n.ai_importance }}</span>
            </div>
          </div>
        </div>
      </div>
      <div v-else class="empty">暂无要闻，运行「一键采集」或 `manage.py fetch_news` 生成</div>
    </section>

    <!-- 最新资讯 -->
    <section class="home-section">
      <div class="section-head">
        <h3 class="section-title">🗞 最新资讯</h3>
        <div class="src-filter">
          <button class="src-chip" :class="{ active: !source }" @click="toggleSource('')">全部</button>
          <button
            v-for="s in sources"
            :key="s.source_name"
            class="src-chip"
            :class="{ active: source === s.source_name }"
            @click="toggleSource(s.source_name)"
          >{{ s.source_name }} <em>{{ s.cnt }}</em></button>
        </div>
      </div>
      <div v-if="items.length" class="feed-list">
        <a v-for="n in items" :key="n.id" :href="n.source_url" target="_blank" rel="noopener" class="feed-row">
          <span class="feed-imp">{{ n.ai_importance }}</span>
          <span class="feed-title">{{ n.title }}</span>
          <span class="feed-src">{{ n.source_name }}</span>
          <span class="feed-time">{{ timeAgo(n.published_at) }}</span>
        </a>
      </div>
      <div v-else-if="!loading" class="empty">暂无资讯</div>
      <button v-if="hasMore" class="load-more" :disabled="loading" @click="loadMore">加载更多</button>
    </section>
  </div>
</template>

<script setup>
import { ref, computed, onMounted } from 'vue'
import { getNewsDigest, getNews, getNewsSources } from '../api'

const digest = ref({ official: [], tech: [] })
const items = ref([])
const sources = ref([])
const source = ref('')
const page = ref(1)
const hasMore = ref(false)
const loading = ref(false)

// 今日要闻（官方权威新闻；科技板块已移除，与抖音热榜覆盖重叠）
const digestBlocks = computed(() => [
  { key: 'official', title: '🏛 官方要闻', items: digest.value.official || [] },
])
const digestHasItems = computed(() => digestBlocks.value.some(b => b.items.length))

function timeAgo(ts) {
  if (!ts) return ''
  const diff = Date.now() - new Date(ts).getTime()
  const min = Math.floor(diff / 60000)
  if (min < 1) return '刚刚'
  if (min < 60) return `${min} 分钟前`
  const hr = Math.floor(min / 60)
  if (hr < 24) return `${hr} 小时前`
  return `${Math.floor(hr / 24)} 天前`
}

async function fetchStream(pageNo) {
  loading.value = true
  try {
    const data = await getNews({
      page: pageNo, page_size: 10, ordering: '-published_at',
      source: source.value || undefined,
    })
    if (pageNo === 1) items.value = data.results || []
    else items.value = [...items.value, ...(data.results || [])]
    hasMore.value = !!data.next
  } catch {
    /* 静默失败，保留已加载 */
  } finally {
    loading.value = false
  }
}

function loadMore() {
  page.value += 1
  fetchStream(page.value)
}

function toggleSource(name) {
  source.value = name
  page.value = 1
  fetchStream(1)
}

onMounted(() => {
  getNewsDigest().then(d => {
    const dd = d || {}
    digest.value = { official: dd.official || [], tech: dd.tech || [] }
  }).catch(() => {})
  getNewsSources().then(d => { sources.value = d || [] }).catch(() => {})
  fetchStream(1)
})
</script>

<style scoped>
.news-page {
  max-width: 1080px;
  margin: 0 auto;
}
.home-section {
  margin-bottom: 32px;
}
.section-head {
  display: flex;
  align-items: baseline;
  justify-content: space-between;
  margin-bottom: 14px;
  flex-wrap: wrap;
  gap: 8px;
}
.section-title {
  font-size: 18px;
  font-weight: 700;
  color: var(--text-primary);
  margin: 0;
}
.section-hint {
  font-size: 12px;
  color: var(--text-muted);
}

/* 今日要闻 */
.digest-blocks {
  display: flex;
  flex-direction: column;
  gap: 24px;
}
.digest-block-title {
  font-size: 14px;
  font-weight: 700;
  color: var(--text-secondary);
  margin: 0 0 10px;
}
.digest-list {
  border: 1px solid var(--border-color);
  border-radius: var(--radius-card);
  overflow: hidden;
  background: var(--bg-card);
}
.digest-card {
  display: flex;
  align-items: flex-start;
  gap: 12px;
  padding: 14px 16px;
  border-bottom: 1px solid var(--border-color);
  transition: background 0.15s;
}
.digest-card:last-child {
  border-bottom: none;
}
.digest-card:hover {
  background: var(--bg-card-hover);
}
.digest-rank {
  flex: none;
  width: 24px;
  height: 24px;
  border-radius: 6px;
  display: flex;
  align-items: center;
  justify-content: center;
  font-size: 12px;
  font-weight: 700;
  background: var(--bg-primary);
  color: var(--text-muted);
  margin-top: 2px;
}
.digest-rank.top {
  background: #fef2f2;
  color: #dc2626;
}
.digest-body {
  flex: 1;
  min-width: 0;
}
.digest-title-row {
  display: flex;
  align-items: center;
  gap: 8px;
}
.digest-title {
  color: var(--text-primary);
  font-size: 15px;
  font-weight: 600;
  text-decoration: none;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}
.digest-title:hover {
  color: var(--color-accent);
}
.digest-src {
  flex: none;
  font-size: 11px;
  color: var(--text-muted);
  background: var(--bg-primary);
  padding: 1px 8px;
  border-radius: 8px;
}
.digest-cluster {
  flex: none;
  font-size: 11px;
  color: var(--color-ai);
}
.digest-summary {
  margin: 4px 0 0;
  font-size: 13px;
  color: var(--text-secondary);
  line-height: 1.5;
  display: -webkit-box;
  -webkit-line-clamp: 2;
  -webkit-box-orient: vertical;
  overflow: hidden;
}
.digest-imp {
  flex: none;
  min-width: 26px;
  height: 26px;
  border-radius: 8px;
  display: flex;
  align-items: center;
  justify-content: center;
  font-size: 13px;
  font-weight: 700;
  background: var(--bg-primary);
  color: var(--color-ai);
}
.digest-imp.hi {
  background: #fef2f2;
  color: #dc2626;
}

/* 最新资讯 */
.src-filter {
  display: flex;
  gap: 6px;
  flex-wrap: wrap;
}
.src-chip {
  display: inline-flex;
  align-items: center;
  gap: 4px;
  padding: 3px 10px;
  border-radius: 16px;
  border: 1px solid var(--border-color);
  background: var(--bg-card);
  font-size: 12px;
  color: var(--text-secondary);
  cursor: pointer;
  transition: all 0.15s;
}
.src-chip:hover {
  background: var(--bg-card-hover);
}
.src-chip.active {
  background: var(--color-accent);
  border-color: var(--color-accent);
  color: #fff;
}
.src-chip em {
  font-style: normal;
  font-size: 11px;
  opacity: 0.7;
}
.feed-list {
  border: 1px solid var(--border-color);
  border-radius: var(--radius-card);
  overflow: hidden;
  background: var(--bg-card);
}
.feed-row {
  display: flex;
  align-items: center;
  gap: 10px;
  padding: 12px 16px;
  border-bottom: 1px solid var(--border-color);
  text-decoration: none;
  transition: background 0.15s;
}
.feed-row:last-child {
  border-bottom: none;
}
.feed-row:hover {
  background: var(--bg-card-hover);
}
.feed-imp {
  flex: none;
  width: 22px;
  height: 22px;
  border-radius: 6px;
  display: flex;
  align-items: center;
  justify-content: center;
  font-size: 12px;
  font-weight: 700;
  background: var(--bg-primary);
  color: var(--color-ai);
}
.feed-title {
  flex: 1;
  color: var(--text-primary);
  font-size: 14px;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}
.feed-row:hover .feed-title {
  color: var(--color-accent);
}
.feed-src {
  flex: none;
  font-size: 11px;
  color: var(--text-muted);
  background: var(--bg-primary);
  padding: 1px 8px;
  border-radius: 8px;
}
.feed-time {
  flex: none;
  width: 72px;
  text-align: right;
  font-size: 12px;
  color: var(--text-muted);
}
.load-more {
  display: block;
  margin: 16px auto 0;
  padding: 8px 24px;
  border-radius: 20px;
  border: 1px solid var(--border-color);
  background: var(--bg-card);
  color: var(--text-secondary);
  font-size: 13px;
  cursor: pointer;
}
.load-more:hover {
  background: var(--bg-card-hover);
  color: var(--text-primary);
}
.empty {
  text-align: center;
  padding: 48px 0;
  color: var(--text-muted);
  font-size: 14px;
  border: 1px dashed var(--border-color);
  border-radius: var(--radius-card);
}
</style>
