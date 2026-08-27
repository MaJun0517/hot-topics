// 跨组件数据刷新信号：一键采集完成后触发，首页/列表页 watch 后重新拉数据（免整页 reload）
import { ref } from 'vue'

export const refreshTick = ref(0)

export function triggerRefresh() {
  refreshTick.value++
}
