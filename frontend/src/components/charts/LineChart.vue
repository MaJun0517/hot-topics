<template>
  <BaseChart :option="option" :height="height" />
</template>

<script setup>
import { computed } from 'vue'
import BaseChart from './BaseChart.vue'
import { getChartColors } from '../../utils/chartTheme'

const props = defineProps({
  data: { type: Array, required: true }, // [{date, value}]
  height: { type: String, default: '220px' },
  color: { type: String, default: null },
})

const option = computed(() => {
  const c = getChartColors()
  const color = props.color || c.blue
  return {
    grid: { left: 44, right: 12, top: 18, bottom: 26 },
    tooltip: { trigger: 'axis' },
    xAxis: {
      type: 'category',
      data: props.data.map(d => d.date),
      axisLine: { lineStyle: { color: c.axis } },
      axisLabel: { color: c.text, fontSize: 10 },
    },
    yAxis: {
      type: 'value',
      splitLine: { lineStyle: { color: c.split } },
      axisLabel: { color: c.text, fontSize: 10 },
    },
    series: [{
      type: 'line',
      smooth: true,
      showSymbol: false,
      data: props.data.map(d => d.value),
      lineStyle: { width: 2, color },
      areaStyle: {
        color: {
          type: 'linear', x: 0, y: 0, x2: 0, y2: 1,
          colorStops: [
            { offset: 0, color: color + '55' },
            { offset: 1, color: color + '08' },
          ],
        },
      },
    }],
  }
})
</script>
