// 平台 slug → lucide 图标组件（替代后端返回的 emoji 图标，风格与线性设计语言统一）
import { MessageCircle, Search, Music2, Tv, Rss } from 'lucide-vue-next'

const PLATFORM_ICONS = {
  weibo: MessageCircle,
  baidu: Search,
  douyin: Music2,
  bilibili: Tv,
  rss: Rss,
}

export function platformIcon(slug) {
  return PLATFORM_ICONS[slug] || Rss
}
