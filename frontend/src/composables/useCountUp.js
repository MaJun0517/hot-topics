import { ref, watch, onMounted, onBeforeUnmount } from 'vue'

// KPI 数字滚动：useCountUp(() => 328) → { display }，400ms ease-out。
// 参数为 getter 函数，异步数据到达后 watch 会重跑动画。
export function useCountUp(getter, duration = 400) {
  const display = ref(0)
  let raf = null

  function run() {
    const to = Number(getter()) || 0
    const start = performance.now()
    cancelAnimationFrame(raf)
    function tick(now) {
      const p = Math.min((now - start) / duration, 1)
      const eased = 1 - Math.pow(1 - p, 3)
      display.value = Math.round(to * eased)
      if (p < 1) raf = requestAnimationFrame(tick)
    }
    raf = requestAnimationFrame(tick)
  }

  onMounted(run)
  watch(getter, run)
  onBeforeUnmount(() => cancelAnimationFrame(raf))
  return display
}
