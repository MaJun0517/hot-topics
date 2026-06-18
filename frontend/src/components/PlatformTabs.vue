<template>
  <div class="platform-tabs">
    <button
      v-for="tab in tabs"
      :key="tab.slug"
      :class="['tab', { active: activeSlug === tab.slug }]"
      :style="tabStyle(tab)"
      @click="$emit('select', tab.slug)"
    >
      {{ tab.icon }} {{ tab.name }}
    </button>
  </div>
</template>

<script setup>
const props = defineProps({
  platforms: { type: Array, required: true },
  activeSlug: { type: String, default: '' },
})
defineEmits(['select'])

const tabs = [
  { slug: '', name: '全部', icon: '', color: '#1a1a2e' },
  ...props.platforms,
]

function tabStyle(tab) {
  if (props.activeSlug === tab.slug) {
    const bg = tab.slug ? tab.color : 'var(--tab-active-bg)'
    return { background: bg, color: '#fff', borderColor: bg }
  }
  return {
    background: 'var(--tab-inactive-bg)',
    color: 'var(--tab-inactive-text)',
    borderColor: 'var(--tab-inactive-border)',
  }
}
</script>

<style scoped>
.platform-tabs {
  display: flex;
  flex-wrap: wrap;
  gap: 8px;
  margin-bottom: 20px;
}
.tab {
  padding: 6px 16px;
  border-radius: var(--radius-tab);
  font-size: 13px;
  font-weight: 500;
  border: 1px solid transparent;
  transition: all var(--transition);
}
.tab:hover:not(.active) {
  border-color: var(--border-color);
}
</style>
