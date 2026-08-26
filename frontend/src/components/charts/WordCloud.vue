<template>
  <div class="word-cloud">
    <span
      v-for="(w, i) in sized"
      :key="w.name + i"
      class="wc-tag"
      :style="{ fontSize: w.size + 'px', color: w.color }"
      :title="w.name"
    >{{ w.name }}</span>
    <span v-if="!words.length" class="wc-empty">暂无关键词</span>
  </div>
</template>

<script setup>
import { computed } from 'vue'
import { getChartColors } from '../../utils/chartTheme'

// CSS 词云：字号按 value 线性缩放（echarts-wordcloud 与项目 echarts6 不兼容，改用纯 CSS）
const props = defineProps({
  words: { type: Array, required: true }, // [{name, value}]
  height: { type: String, default: '150px' },
})

const sized = computed(() => {
  const c = getChartColors()
  const vals = props.words.map(w => w.value)
  const min = Math.min(...vals, 0)
  const max = Math.max(...vals, 1)
  const range = max - min || 1
  return props.words.map((w, i) => ({
    name: w.name,
    size: 11 + ((w.value - min) / range) * 13, // 11–24px
    color: c.palette[i % c.palette.length],
  }))
})
</script>

<style scoped>
.word-cloud {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 4px 10px;
  padding: 4px 2px;
  min-height: v-bind(height);
  align-content: center;
}
.wc-tag {
  font-weight: 600;
  line-height: 1.2;
  cursor: default;
}
.wc-empty {
  font-size: 12px;
  color: var(--text-muted);
}
</style>
