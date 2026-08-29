<template>
  <div class="tool-result">
    <!-- 错误结果 -->
    <div v-if="errorText" class="tr-error">{{ errorText }}</div>

    <!-- 空结果 -->
    <div v-else-if="empty" class="tr-empty">（无数据）</div>

    <!-- 热点查询 / 上升话题 / 资讯 / 采集状态 / 趋势概览 / 网页调研 / RSS 等 -->
    <template v-else-if="kind === 'hot'">
      <table class="tr-table">
        <thead>
          <tr><th class="c-rank">#</th><th>话题</th><th class="c-p">平台</th><th class="c-heat">热度</th></tr>
        </thead>
        <tbody>
          <tr v-for="(it, i) in items" :key="it.id ?? i">
            <td class="c-rank rank">{{ startIndex + i }}</td>
            <td class="c-title" :title="it.title"><span class="t-link">{{ it.title }}</span></td>
            <td class="c-p">{{ platformName(it.platform) }}</td>
            <td class="c-heat">{{ fmtHeat(it.heat) }}</td>
          </tr>
        </tbody>
      </table>
    </template>

    <template v-else-if="kind === 'rising'">
      <table class="tr-table">
        <thead>
          <tr><th class="c-rank">#</th><th>话题</th><th class="c-p">平台</th><th class="c-heat">热度</th><th class="c-grow">增幅</th></tr>
        </thead>
        <tbody>
          <tr v-for="(it, i) in items" :key="it.title + i">
            <td class="c-rank rank">{{ i + 1 }}</td>
            <td class="c-title" :title="it.title"><span class="t-link">{{ it.title }}</span></td>
            <td class="c-p">{{ platformName(it.platform) }}</td>
            <td class="c-heat">{{ fmtHeat(it.heat) }}</td>
            <td class="c-grow">{{ fmtGrowth(it.growth_ratio) }}</td>
          </tr>
        </tbody>
      </table>
    </template>

    <template v-else-if="kind === 'news'">
      <div class="tr-list">
        <div v-for="(it, i) in items" :key="it.id ?? i" class="tr-item">
          <span class="news-idx">{{ startIndex + i }}</span>
          <span class="news-main">
            <span class="news-title" :title="it.title">{{ it.title }}</span>
            <span class="news-meta">
              <span class="news-src">{{ it.source || it.source_name || '—' }}</span>
              <span v-if="it.importance != null" class="news-imp">重要度 {{ fmtNum(it.importance) }}</span>
            </span>
          </span>
        </div>
      </div>
    </template>

    <template v-else-if="kind === 'collection'">
      <div class="src-list">
        <div v-for="s in items" :key="s.slug" class="src-row">
          <span class="dot" :class="statusDot(s)"></span>
          <span class="src-name" :title="s.name">{{ s.name }}</span>
          <span class="src-chain">{{ (s.backend_chain || []).join(' → ') }}</span>
          <span class="src-count">{{ resultCount(s) }}</span>
          <span class="src-time">{{ fmtDate(s.last_collected_at) }}</span>
        </div>
      </div>
    </template>

    <template v-else-if="kind === 'trend'">
      <div class="trend-sum">
        <div class="kv"><span class="k">分析条数</span><span class="v">{{ fmtNum(data.analyzed_count) }}</span></div>
        <div v-if="data.top_keywords?.length" class="trend-block">
          <span class="lbl">关键词</span>
          <span class="kw-wrap"><span v-for="kw in data.top_keywords" :key="kw" class="kw">{{ kw }}</span></span>
        </div>
        <div v-if="data.sentiment" class="trend-block">
          <span class="lbl">情感</span>
          <span class="sentiment">正面 <b>{{ data.sentiment.positive || 0 }}</b> · 中性 <b>{{ data.sentiment.neutral || 0 }}</b> · 负面 <b>{{ data.sentiment.negative || 0 }}</b></span>
        </div>
        <div v-if="data.trend_summaries?.length" class="trend-block">
          <span class="lbl">趋势摘要</span>
          <ul class="trend-list"><li v-for="(t, i) in data.trend_summaries" :key="i">{{ t.text || t }}</li></ul>
        </div>
      </div>
    </template>

    <template v-else-if="kind === 'text'">
      <div class="text-excerpt">
        <a v-if="data.url" class="src-url" :href="data.url" target="_blank" rel="noopener">🔗 {{ data.url }}</a>
        <p class="excerpt">{{ data.text || '（无正文内容）' }}</p>
      </div>
    </template>

    <template v-else-if="kind === 'links'">
      <div class="tr-list">
        <div v-for="(it, i) in items" :key="i" class="tr-item">
          <span class="news-idx">{{ i + 1 }}</span>
          <a v-if="it.url" class="link-title" :href="it.url" target="_blank" rel="noopener" :title="it.title">{{ it.title }}</a>
          <span v-else class="link-title">{{ it.title }}</span>
        </div>
      </div>
    </template>

    <!-- 飞书推送结果 -->
    <template v-else-if="kind === 'push'">
      <div class="push-result">
        <span class="push-badge" :class="data.pushed ? 'ok' : 'err'">{{ data.pushed ? '已推送' : '推送失败' }}</span>
        <span class="push-type">{{ data.report_type === 'digest' ? '📰 每日要闻' : '📊 热点速报' }}</span>
        <span class="push-recipient mono">{{ data.recipient_type === 'chat' ? '群' : '用户' }} {{ data.recipient || '—' }}</span>
        <span v-if="data.message_id" class="push-mid mono">#{{ data.message_id }}</span>
        <span class="push-status">{{ data.status }}</span>
      </div>
    </template>

    <!-- 语义检索：历史相似内容（带相似度分数） -->
    <template v-else-if="kind === 'semantic'">
      <div class="tr-list">
        <div v-for="(it, i) in items" :key="it.id ?? i" class="tr-item">
          <span class="news-idx">{{ i + 1 }}</span>
          <span class="news-main">
            <a v-if="it.url" class="news-title" :href="it.url" target="_blank" rel="noopener" :title="it.title">{{ it.title }}</a>
            <span v-else class="news-title" :title="it.title">{{ it.title }}</span>
            <span class="news-meta">
              <span class="sem-kind">{{ it.kind === 'news' ? '资讯' : '热点' }}</span>
              <span class="news-src">{{ it.platform || '—' }}</span>
              <span v-if="it.heat != null" class="news-imp">热度 {{ fmtHeat(it.heat) }}</span>
              <span class="sem-dist">相似 {{ it.distance != null ? Number(it.distance).toFixed(2) : '—' }}</span>
            </span>
          </span>
        </div>
      </div>
    </template>

    <!-- 兜底：折叠 JSON -->
    <div v-else class="tr-json-wrap">
      <button class="json-toggle" @click="jsonOpen = !jsonOpen">
        <span class="caret" :class="{ open: jsonOpen }">▸</span> 原始数据
      </button>
      <pre v-if="jsonOpen" class="tr-json">{{ jsonText }}</pre>
    </div>
  </div>
</template>

<script setup>
import { computed, ref } from 'vue'

const props = defineProps({
  toolName: { type: String, default: '' },
  result: { type: [Object, String, Array], default: null },
})

const jsonOpen = ref(false)

// 归一化：live 传对象，DB 重放传字符串
const data = computed(() => {
  const r = props.result
  if (typeof r === 'string') {
    try { return JSON.parse(r) } catch (_) { return null }
  }
  return r
})

const dataObj = computed(() => (data.value && typeof data.value === 'object' && !Array.isArray(data.value) ? data.value : {}))
const errorText = computed(() => (typeof data.value?.error === 'string' ? data.value.error : ''))
const items = computed(() => {
  const d = data.value
  if (Array.isArray(d)) return d
  if (Array.isArray(d?.items)) return d.items
  if (Array.isArray(d?.sources)) return d.sources
  return []
})
const page = computed(() => Number(dataObj.value.page) || 1)
const pageSize = computed(() => Number(dataObj.value.page_size) || 10)
const startIndex = computed(() => (page.value - 1) * pageSize.value + 1)
const empty = computed(() => {
  if (errorText.value) return false
  if (kind.value === 'json') return false
  if (kind.value === 'text') return !data.value?.text
  if (kind.value === 'trend') {
    const d = dataObj.value
    return !d.analyzed_count && !(d.top_keywords?.length) && !(d.trend_summaries?.length)
  }
  return items.value.length === 0
})

const kind = computed(() => {
  const n = props.toolName
  if (n === 'query_hot_topics') return 'hot'
  if (n === 'get_rising_topics') return 'rising'
  if (n === 'get_news_digest' || n === 'query_news') return 'news'
  if (n === 'get_collection_status') return 'collection'
  if (n === 'get_trend_overview') return 'trend'
  if (n === 'web_lookup') return 'text'
  if (n === 'rss_read' || n === 'platform_search') return 'links'
  if (n === 'semantic_search') return 'semantic'
  if (n === 'push_feishu') return 'push'
  return 'json'
})

const jsonText = computed(() => {
  const v = data.value
  if (v === null || v === undefined) return ''
  const s = JSON.stringify(v, null, 2)
  return s.length > 2000 ? s.slice(0, 2000) + '\n…（过长已截断）' : s
})

// --------- 格式化 ---------

const PLATFORM_NAMES = { weibo: '微博', baidu: '百度', douyin: '抖音', bilibili: 'B站' }

function platformName(slug) {
  return PLATFORM_NAMES[slug] || slug || '—'
}

function fmtHeat(h) {
  if (h == null) return '—'
  if (h >= 10000) return (h / 10000).toFixed(1) + '万'
  return Number(h).toLocaleString('zh-CN')
}

function fmtGrowth(r) {
  return r == null ? '—' : `+${Math.round(r * 100)}%`
}

function fmtNum(n) {
  return n == null ? '—' : Number(n).toLocaleString('zh-CN')
}

function fmtDate(iso) {
  if (!iso) return '—'
  const d = new Date(iso)
  if (isNaN(d.getTime())) return '—'
  const now = Date.now()
  const diff = now - d.getTime()
  const min = Math.floor(diff / 60000)
  if (min < 1) return '刚刚'
  if (min < 60) return `${min} 分钟前`
  const hr = Math.floor(min / 60)
  if (hr < 24) return `${hr} 小时前`
  return `${String(d.getMonth() + 1).padStart(2, '0')}-${String(d.getDate()).padStart(2, '0')} ${String(d.getHours()).padStart(2, '0')}:${String(d.getMinutes()).padStart(2, '0')}`
}

function resultCount(s) {
  const r = s.last_result
  if (!r) return '—'
  if (r.count != null) return `${r.count} 条`
  return r.status || '—'
}

function statusDot(s) {
  const st = s.last_result?.status
  if (st === 'ok' || s.last_result?.count != null) return 'ok'
  if (st === 'error') return 'err'
  return 'warn'
}
</script>

<style scoped>
.tool-result {
  margin-top: 6px;
  min-width: 0;
}
.tr-error {
  font-size: 12px;
  color: var(--color-error);
  background: var(--color-error-bg);
  border-radius: 6px;
  padding: 6px 10px;
}
.tr-empty {
  font-size: 12px;
  color: var(--text-muted);
  padding: 4px 0;
}
.tr-table {
  width: 100%;
  border-collapse: collapse;
  font-size: 12px;
}
.tr-table th {
  text-align: left;
  font-weight: 600;
  color: var(--text-muted);
  padding: 4px 8px;
  border-bottom: 1px solid var(--border-node);
  font-size: 11px;
}
.tr-table td {
  padding: 5px 8px;
  border-bottom: 1px solid var(--border-color);
  vertical-align: top;
}
.tr-table tr:last-child td {
  border-bottom: none;
}
.c-rank { width: 32px; color: var(--text-muted); font-variant-numeric: tabular-nums; }
.rank.top3 { color: var(--color-error); font-weight: 700; }
.c-p { width: 48px; color: var(--text-secondary); white-space: nowrap; }
.c-heat { width: 64px; text-align: right; color: var(--text-secondary); font-variant-numeric: tabular-nums; }
.c-grow { width: 52px; text-align: right; color: var(--color-success); font-variant-numeric: tabular-nums; }
.c-title { min-width: 0; }
.t-link {
  color: var(--text-primary);
  display: -webkit-box;
  -webkit-line-clamp: 2;
  -webkit-box-orient: vertical;
  overflow: hidden;
  word-break: break-all;
}
.tr-list {
  display: flex;
  flex-direction: column;
}
.tr-item {
  display: flex;
  gap: 8px;
  padding: 5px 0;
  border-bottom: 1px solid var(--border-color);
  font-size: 12.5px;
  align-items: baseline;
}
.tr-item:last-child {
  border-bottom: none;
}
.news-idx {
  flex: none;
  width: 18px;
  color: var(--text-muted);
  font-variant-numeric: tabular-nums;
  font-size: 11px;
  text-align: right;
}
.news-main {
  flex: 1;
  min-width: 0;
  display: flex;
  flex-direction: column;
}
.news-title, .link-title {
  color: var(--text-primary);
  word-break: break-all;
}
.link-title {
  flex: 1;
  min-width: 0;
}
.news-meta {
  display: flex;
  gap: 10px;
  font-size: 11px;
  color: var(--text-muted);
  margin-top: 1px;
}
.news-imp {
  color: var(--color-accent);
}
.sem-kind {
  color: var(--text-secondary);
}
.push-result {
  display: flex;
  flex-wrap: wrap;
  gap: 8px;
  align-items: center;
  font-size: 13px;
  padding: 2px 0;
}
.push-badge {
  padding: 1px 10px;
  border-radius: 999px;
  font-size: 12px;
  font-weight: 600;
}
.push-badge.ok {
  background: rgba(5, 150, 105, 0.12);
  color: var(--color-success);
}
.push-badge.err {
  background: rgba(220, 38, 38, 0.12);
  color: var(--color-error);
}
.push-type {
  font-weight: 600;
  color: var(--text-primary);
}
.push-recipient,
.push-mid {
  color: var(--text-muted);
}
.push-status {
  color: var(--text-secondary);
}
.mono {
  font-family: ui-monospace, SFMono-Regular, monospace;
  font-size: 12px;
}
.sem-dist {
  color: var(--color-accent);
  font-variant-numeric: tabular-nums;
}
.src-list {
  display: flex;
  flex-direction: column;
}
.src-row {
  display: flex;
  align-items: center;
  gap: 8px;
  padding: 5px 0;
  font-size: 12px;
  border-bottom: 1px solid var(--border-color);
}
.src-row:last-child {
  border-bottom: none;
}
.dot {
  flex: none;
  width: 8px;
  height: 8px;
  border-radius: 50%;
}
.dot.ok { background: var(--color-success); }
.dot.err { background: var(--color-error); }
.dot.warn { background: var(--color-warn); }
.src-name {
  flex: none;
  max-width: 120px;
  color: var(--text-primary);
  font-weight: 500;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}
.src-chain {
  flex: none;
  font-size: 10.5px;
  color: var(--text-muted);
  background: var(--bg-node-hover);
  padding: 1px 6px;
  border-radius: 999px;
}
.src-count {
  flex: none;
  color: var(--text-secondary);
}
.src-time {
  margin-left: auto;
  flex: none;
  color: var(--text-muted);
  font-size: 11px;
}
.trend-sum {
  display: flex;
  flex-direction: column;
  gap: 6px;
  font-size: 12px;
}
.trend-sum .kv {
  display: flex;
  gap: 8px;
}
.trend-sum .k {
  color: var(--text-muted);
  width: 56px;
  flex: none;
}
.trend-sum .v {
  color: var(--text-primary);
}
.trend-block .lbl {
  display: block;
  color: var(--text-muted);
  font-size: 11px;
  margin-bottom: 4px;
}
.kw-wrap {
  display: flex;
  flex-wrap: wrap;
  gap: 4px;
}
.kw {
  font-size: 11px;
  color: var(--color-accent);
  background: var(--bubble-user-bg);
  padding: 2px 8px;
  border-radius: 999px;
}
.sentiment {
  color: var(--text-secondary);
}
.sentiment b {
  color: var(--text-primary);
  font-variant-numeric: tabular-nums;
}
.trend-list {
  margin: 0;
  padding-left: 16px;
  color: var(--text-secondary);
  line-height: 1.6;
}
.text-excerpt {
  font-size: 12px;
  color: var(--text-secondary);
  line-height: 1.6;
}
.src-url {
  display: inline-block;
  color: var(--color-accent);
  text-decoration: none;
  word-break: break-all;
  margin-bottom: 4px;
}
.excerpt {
  margin: 0;
  max-height: 120px;
  overflow-y: auto;
  word-break: break-all;
}
.tr-json-wrap {
  font-size: 12px;
}
.json-toggle {
  display: inline-flex;
  align-items: center;
  gap: 4px;
  border: none;
  background: none;
  cursor: pointer;
  font-size: 11px;
  color: var(--text-muted);
  padding: 2px 0;
}
.caret {
  display: inline-block;
  transition: transform 0.15s;
}
.caret.open {
  transform: rotate(90deg);
}
.tr-json {
  font-size: 11.5px;
  line-height: 1.5;
  color: var(--text-secondary);
  background: var(--bg-primary);
  border-radius: 6px;
  padding: 6px 8px;
  overflow-x: auto;
  white-space: pre-wrap;
  word-break: break-all;
  margin: 4px 0 0;
  max-height: 200px;
  overflow-y: auto;
}
</style>
