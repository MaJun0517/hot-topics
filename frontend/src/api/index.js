import axios from 'axios'

const api = axios.create({
  baseURL: '/api',
  timeout: 30000,
})

// 请求拦截器：自动附带 Token
api.interceptors.request.use(config => {
  const token = localStorage.getItem('auth_token')
  if (token) {
    config.headers.Authorization = `Token ${token}`
  }
  return config
})

// --------- Article / Platform APIs ---------

export function getPlatforms() {
  return api.get('/platforms/').then(r => r.data.results)
}

export function getArticles(params = {}) {
  const query = {}
  if (params.platform) query.platform = params.platform
  if (params.q) query.q = params.q
  if (params.page) query.page = params.page
  if (params.page_size) query.page_size = params.page_size
  if (params.ordering) query.ordering = params.ordering
  return api.get('/articles/', { params: query }).then(r => r.data)
}

export function getArticle(id) {
  return api.get(`/articles/${id}/`).then(r => r.data)
}

// --------- Auth APIs ---------

export const authAPI = {
  register(fields) {
    return api.post('/auth/register/', fields).then(r => r.data)
  },
  login(username, password) {
    return api.post('/auth/login/', { username, password }).then(r => r.data)
  },
  logout() {
    return api.post('/auth/logout/').then(r => r.data)
  },
  me() {
    return api.get('/auth/me/').then(r => r.data)
  },
}

// --------- News（资讯流）APIs ---------

export function getNews(params = {}) {
  const query = {}
  if (params.digest) query.digest = params.digest
  if (params.source) query.source = params.source
  if (params.q) query.q = params.q
  if (params.page) query.page = params.page
  if (params.page_size) query.page_size = params.page_size
  if (params.ordering) query.ordering = params.ordering
  return api.get('/news/', { params: query }).then(r => r.data)
}

export function getNewsDigest() {
  return api.get('/news/digest/').then(r => r.data)
}

export function getNewsSources() {
  return api.get('/news/sources/').then(r => r.data)
}

export function getNewsDetail(id) {
  return api.get(`/news/${id}/`).then(r => r.data)
}

// --------- Refresh API ---------

export function refreshData() {
  // 刷新为长任务：抓取并发 ~20s + LLM 摘要最多 ~7 次调用(每次≤30s) + 飞书推送
  // 前端超时需覆盖后端最坏情况，否则会提前报错而后端仍在执行
  return api.post('/refresh/', null, { timeout: 300000 }).then(r => r.data)
}

// --------- AI APIs ---------

export function analyzeArticles() {
  return api.post('/analyze/', null, { timeout: 120000 }).then(r => r.data)
}

export function getTrends(platform = null) {
  const params = {}
  if (platform) params.platform = platform
  return api.get('/trends/', { params }).then(r => r.data)
}

export function getRelated(id) {
  return api.get(`/articles/${id}/related/`).then(r => r.data)
}

export function getHeatHistory(days = 7) {
  return api.get('/heat-history/', { params: { days } }).then(r => r.data)
}

export default api
