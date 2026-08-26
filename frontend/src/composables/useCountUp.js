import { ref, onMounted, onBeforeUnmount } from 'vue'

// KPI 数字滚动：useCountUp(328) → { display }，400ms ease-out，只动数值不触发布局
export function useCountUp(target, duration = 400) {
  const display = ref(0)
  let raf = null

  function run() {
    const to = Number(target) || 0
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
  onBeforeUnmount(() => cancelAnimationFrame(raf))
  return display
}
