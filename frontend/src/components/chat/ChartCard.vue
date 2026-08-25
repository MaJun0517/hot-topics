<template>
  <div class="chart-card">
    <div class="chart-title" v-if="title">{{ title }}</div>
    <div ref="el" class="chart-box"></div>
  </div>
</template>

<script setup>
import { onMounted, onBeforeUnmount, ref } from 'vue'
import * as echarts from 'echarts'

const props = defineProps({
  chart: { type: Object, required: true },
})

const el = ref(null)
let instance = null

const title = props.chart?.title || ''

onMounted(() => {
  const option = props.chart?.option
  if (!option || !el.value) return
  instance = echarts.init(el.value)
  instance.setOption(option)
  const onResize = () => instance && instance.resize()
  window.addEventListener('resize', onResize)
  onBeforeUnmount(() => {
    window.removeEventListener('resize', onResize)
    if (instance) {
      instance.dispose()
      instance = null
    }
  })
})
</script>

<style scoped>
.chart-card {
  border: 1px solid var(--border-color);
  border-radius: 10px;
  background: var(--bg-card);
  padding: 10px 14px;
  max-width: 560px;
}
.chart-title {
  font-weight: 600;
  font-size: 13px;
  color: var(--text-primary);
  margin-bottom: 6px;
}
.chart-box {
  width: 100%;
  height: 300px;
}
</style>
