// v-reveal：视口外的元素加 .reveal-pending（opacity 0），滚动进入视口时移除并加
// .revealed（配合 global.css 的 .reveal 过渡淡入）。首屏内元素默认可见，不闪烁。
// 元素须自带 .reveal 类；尊重 prefers-reduced-motion（CSS 层关闭过渡）。
let observer = null

function ensureObserver() {
  if (observer) return observer
  observer = new IntersectionObserver((entries) => {
    for (const e of entries) {
      if (e.isIntersecting) {
        e.target.classList.remove('reveal-pending')
        e.target.classList.add('revealed')
        observer.unobserve(e.target)
      }
    }
  }, { rootMargin: '0px 0px -40px', threshold: 0.05 })
  return observer
}

export default {
  mounted(el) {
    if (!('IntersectionObserver' in window)) return
    const rect = el.getBoundingClientRect()
    if (rect.top >= window.innerHeight) {
      el.classList.add('reveal-pending')
      ensureObserver().observe(el)
    }
  },
  unmounted(el) {
    observer?.unobserve(el)
  },
}
