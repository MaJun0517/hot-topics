import { defineStore } from 'pinia'

// 平台热榜弹窗：多开 + 可拖动。modals 为打开的窗口列表，各带 id/platform/z 层级。
export const usePlatformModal = defineStore('platformModal', {
  state: () => ({ modals: [], zTop: 30, nextId: 1 }),
  actions: {
    open(platform) {
      // 同一平台已开则置顶，不重复开
      const existing = this.modals.find(m => m.platform.slug === platform.slug)
      if (existing) {
        this.zTop += 10
        existing.z = this.zTop
        return existing.id
      }
      this.zTop += 10
      const id = this.nextId++
      this.modals.push({ id, platform, z: this.zTop })
      return id
    },
    close(id) {
      const i = this.modals.findIndex(m => m.id === id)
      if (i !== -1) this.modals.splice(i, 1)
    },
    bringToFront(id) {
      const m = this.modals.find(x => x.id === id)
      if (m) {
        this.zTop += 10
        m.z = this.zTop
      }
    },
  },
})
