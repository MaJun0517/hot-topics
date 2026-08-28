<template>
  <!-- 渲染纯 slot，把「当前已 reveal 的文本」暴露给父级（父级负责 markdown 渲染） -->
  <slot :visible="visible">{{ visible }}</slot>
</template>

<script setup>
import { ref, watch, onMounted, onBeforeUnmount } from 'vue'

// 打字机 reveal：后端每步是完整文本（stream_mode='values'），由前端做快速逐字/逐块
// reveal 动画。短文逐字（贴近打字机）、长文按块并在 ~800ms 内完成，避免长文本动画拖沓。
// tick：每 reveal 一块（供父级滚动跟随）；done：reveal 完成。
const props = defineProps({
  text: { type: String, default: '' },
  animate: { type: Boolean, default: false },
})

const emit = defineEmits(['tick', 'done'])

const visible = ref('')
let timer = null

function clear() {
  if (timer) {
    clearInterval(timer)
    timer = null
  }
}

function finish() {
  clear()
  visible.value = props.text || ''
  emit('done')
}

function start() {
  clear()
  const text = props.text || ''
  if (!props.animate || !text) {
    visible.value = text
    emit('done')
    return
  }
  if (typeof window !== 'undefined' && window.matchMedia?.('(prefers-reduced-motion: reduce)').matches) {
    visible.value = text
    emit('done')
    return
  }
  const n = text.length
  const ticks = Math.min(Math.max(Math.ceil(n / 3), Math.min(n, 30)), 40)
  const step = Math.max(1, Math.ceil(n / ticks))
  let i = 0
  timer = setInterval(() => {
    i += step
    if (i >= n) {
      visible.value = text
      finish()
      return
    }
    visible.value = text.slice(0, i)
    emit('tick')
  }, 20)
}

watch([() => props.text, () => props.animate], () => {
  if (!props.animate) finish() // 后端 done/error 后立即补全，停掉 reveal
  else start()
})

onMounted(start)
onBeforeUnmount(clear)
</script>
