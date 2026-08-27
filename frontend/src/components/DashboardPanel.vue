<template>
  <section class="dash-panel reveal" v-reveal>
    <header class="dash-head">
      <component :is="icon" v-if="typeof icon !== 'string'" :size="15" class="dash-icon" />
      <span v-else class="dash-icon">{{ icon }}</span>
      <span class="dash-title">{{ title }}</span>
      <slot name="extra" />
    </header>
    <div class="dash-body">
      <slot />
    </div>
  </section>
</template>

<script setup>
defineProps({
  title: { type: String, required: true },
  // icon：字符串 emoji 或 lucide 组件（函数/对象）
  icon: { type: [String, Object, Function], default: '📊' },
})
</script>

<style scoped>
.dash-panel {
  background: var(--bg-card);
  border: 1px solid var(--border-color);
  border-radius: var(--radius-card);
  padding: 12px;
}
.dash-head {
  display: flex;
  align-items: center;
  gap: 6px;
  margin-bottom: 10px;
}
.dash-icon {
  font-size: 15px;
}
.dash-title {
  font-size: 13px;
  font-weight: 700;
  color: var(--text-primary);
}
.dash-body {
  font-size: 12px;
}
</style>
