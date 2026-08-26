<template>
  <div class="platform-tabs" :class="{ compact }">
    <button
      v-for="p in platforms"
      :key="p.slug"
      class="tab"
      :class="{ active: activeSlug === p.slug }"
      :style="tabStyle(p, activeSlug === p.slug, compact)"
      @click="$emit('select', p.slug)"
    >
      <span class="tab-icon">{{ p.icon }}</span>
      <span class="tab-name">{{ p.name }}</span>
    </button>
  </div>
</template>

<script setup>
defineProps({
  platforms: { type: Array, required: true },
  activeSlug: { type: String, default: '' },
  compact: { type: Boolean, default: false }, // 顶栏紧凑版（无吸顶/无大间距）
})
defineEmits(['select'])

function tabStyle(p, isActive, compact) {
  if (compact) {
    // 顶栏分段控件：无边框，选中为白底浮起 + accent 蓝文字
    return isActive
      ? { background: 'var(--bg-card)', color: 'var(--color-accent)' }
      : {}
  }
  if (isActive) {
    return { background: p.color, color: '#fff', borderColor: p.color }
  }
  return { borderColor: p.color + '40', color: p.color }
}
</script>

<style scoped>
.platform-tabs {
  display: flex;
  gap: 10px;
  flex-wrap: wrap;
  justify-content: center;
  margin-bottom: 24px;
  /* 吸顶：固定在 header 下方 */
  position: sticky;
  top: 56px;
  z-index: 99;
  background: var(--bg-primary);
  padding: 8px 0;
  margin-top: -8px;
}
.tab {
  display: flex;
  align-items: center;
  gap: 6px;
  padding: 10px 20px;
  border-radius: 24px;
  border: 2px solid;
  font-size: 15px;
  font-weight: 600;
  cursor: pointer;
  transition: all 0.2s ease;
  background: var(--bg-card);
}
.tab:hover {
  transform: translateY(-1px);
  opacity: 0.9;
}
.tab.active {
  box-shadow: 0 4px 12px rgba(0, 0, 0, 0.15);
}
.tab-icon {
  font-size: 18px;
}
.tab-name {
  white-space: nowrap;
}

/* 顶栏紧凑版 */
.platform-tabs.compact {
  position: static;
  margin: 0;
  padding: 0;
  flex-wrap: nowrap;
  justify-content: flex-start;
  overflow-x: auto;
  scrollbar-width: none;
  /* 重置吸顶版遗留：z-index 99 与背景色会盖住相邻 pill 顶部（层级问题） */
  z-index: auto;
  background: transparent;
}
.platform-tabs.compact::-webkit-scrollbar {
  display: none;
}
.platform-tabs.compact .tab {
  padding: 5px 14px;
  font-size: 13px;
  font-weight: 500;
  border: none;
  gap: 5px;
  background: transparent;
  color: var(--text-secondary);
}
.platform-tabs.compact .tab-icon {
  font-size: 15px;
}
/* 顶栏分段控件：悬浮浅底、不上移（避免被轨道容器切割） */
.platform-tabs.compact .tab:hover {
  transform: none;
  background: var(--bg-card-hover);
  color: var(--text-primary);
  opacity: 1;
}
/* 选中：白底浮起 + accent 文字，无投影 */
.platform-tabs.compact .tab.active {
  box-shadow: none;
  background: var(--bg-card);
  color: var(--color-accent);
  font-weight: 600;
}
</style>
