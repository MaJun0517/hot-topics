<template>
  <div ref="el" :style="{ height }"></div>
</template>

<script setup>
import { ref, onMounted, onBeforeUnmount, watch } from 'vue'
import * as echarts from 'echarts/core'
import { LineChart, BarChart, PieChart } from 'echarts/charts'
import {
  GridComponent, TooltipComponent, LegendComponent, TitleComponent,
} from 'echarts/components'
import { CanvasRenderer } from 'echarts/renderers'
import { getChartColors } from '../../utils/chartTheme'

echarts.use([
  LineChart, BarChart, PieChart,
  GridComponent, TooltipComponent, LegendComponent, TitleComponent,
  CanvasRenderer,
])

const props = defineProps({
  option: { type: Object, required: true },
  height: { type: String, default: '220px' },
})

const el = ref(null)
let chart = null
let ro = null

function render() {
  if (!chart) return
  const c = getChartColors()
  chart.setOption({
    animationDuration: 400,
    color: c.palette,
    textStyle: { color: c.text },
    ...props.option,
  }, true)
}

onMounted(() => {
  chart = echarts.init(el.value)
  render()
  if (window.ResizeObserver) {
    ro = new ResizeObserver(() => chart && chart.resize())
    ro.observe(el.value)
  }
})
onBeforeUnmount(() => {
  ro?.disconnect()
  chart?.dispose()
  chart = null
})
watch(() => props.option, render, { deep: true })
watch(() => document.documentElement.dataset.theme, render)
</script>
