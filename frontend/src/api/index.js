import axios from 'axios'

const api = axios.create({
  baseURL: '/api',
  timeout: 10000,
})

export function getPlatforms() {
  return api.get('/platforms/').then(r => r.data.results)
}

export function getArticles(params = {}) {
  const query = {}
  if (params.platform) query.platform = params.platform
  if (params.q) query.q = params.q
  if (params.page) query.page = params.page
  if (params.ordering) query.ordering = params.ordering
  return api.get('/articles/', { params: query }).then(r => r.data)
}

export function getArticle(id) {
  return api.get(`/articles/${id}/`).then(r => r.data)
}

export default api
