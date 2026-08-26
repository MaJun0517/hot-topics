import { defineStore } from 'pinia'

// 平台热榜弹窗状态：点击首页平台卡片 / 顶栏平台按钮时打开
export const usePlatformModal = defineStore('platformModal', {
  state: () => ({ isOpen: false, platform: null }),
  actions: {
    open(platform) {
      this.platform = platform
      this.isOpen = true
    },
    close() {
      this.isOpen = false
      this.platform = null
    },
  },
})
