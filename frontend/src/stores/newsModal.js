import { defineStore } from 'pinia'

// 新闻来源弹窗状态：点击首页新闻来源卡片时打开，条目进详情页
export const useNewsModal = defineStore('newsModal', {
  state: () => ({ isOpen: false, source: null }),
  actions: {
    open(source) {
      this.source = source
      this.isOpen = true
    },
    close() {
      this.isOpen = false
      this.source = null
    },
  },
})
