<template>
  <BaseChart :option="option" :height="height" />
</template>

<script setup>
import { computed } from 'vue'
import BaseChart from './BaseChart.vue'

const props = defineProps({
  categories: { type: Array, required: true },
  values: { type: Array, required: true },
  height: { type: String, default: '160px' },
})

const option = computed(() => ({
  grid: { left: 44, right: 12, top: 16, bottom: 24 },
  tooltip: { trigger: 'axis' },
  xAxis: {
    type: 'category',
    data: props.categories,
    axisLine: { show: false },
    axisTick: { show: false },
    axisLabel: { fontSize: 10 },
  },
  yAxis: { type: 'value', splitLine: { lineStyle: { opacity: 0.5 } }, axisLabel: { fontSize: 10 } },
  series: [{
    type: 'bar',
    data: props.values,
    barMaxWidth: 32,
    itemStyle: { borderRadius: [4, 4, 0, 0] },
  }],
}))
</script>
