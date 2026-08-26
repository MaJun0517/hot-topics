<template>
  <BaseChart :option="option" :height="height" />
</template>

<script setup>
import { computed } from 'vue'
import BaseChart from './BaseChart.vue'

const props = defineProps({
  data: { type: Array, required: true }, // [{name, value}]
  height: { type: String, default: '160px' },
})

const option = computed(() => ({
  tooltip: { trigger: 'item', formatter: '{b}: {c} ({d}%)' },
  legend: { bottom: 0, icon: 'circle', itemWidth: 8, itemHeight: 8, textStyle: { fontSize: 11 } },
  series: [{
    type: 'pie',
    radius: ['52%', '72%'],
    center: ['50%', '42%'],
    itemStyle: { borderRadius: 4, borderWidth: 2 },
    label: { show: false },
    labelLine: { show: false },
    data: props.data,
  }],
}))
</script>
