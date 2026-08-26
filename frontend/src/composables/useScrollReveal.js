// v-reveal：元素进入视口时加 .revealed（配合 global.css 的 .reveal 过渡）。
// 元素须自带 .reveal 类；尊重 prefers-reduced-motion（CSS 层关闭过渡）。
let observer = null

function ensureObserver() {
  if (observer) return observer
  observer = new IntersectionObserver((entries) => {
    for (const e of entries) {
      if (e.isIntersecting) {
        e.target.classList.add('revealed')
        observer.unobserve(e.target)
      }
    }
  }, { rootMargin: '0px 0px -40px', threshold: 0.05 })
  return observer
}

export default {
  mounted(el) {
    if (!('IntersectionObserver' in window)) {
      el.classList.add('revealed')
      return
    }
    ensureObserver().observe(el)
  },
  unmounted(el) {
    observer?.unobserve(el)
  },
}
