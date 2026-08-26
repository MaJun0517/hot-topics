// 首页数据缓存：TTL 内切回首页直接复用上次数据（首帧即内容，不闪骨架/空态）
const TTL = 60 * 1000
let cache = null
let cachedAt = 0

export function getHomeCache() {
  if (cache && Date.now() - cachedAt < TTL) return cache
  return null
}

export function setHomeCache(data) {
  cache = data
  cachedAt = Date.now()
}
