<template>
  <div class="stats-strip">
    <div class="stat">
      <span class="stat-num">{{ stats.total ?? '—' }}</span>
      <span class="stat-label">今日热点</span>
    </div>
    <div class="stat">
      <span class="stat-num">{{ stats.platformCount ?? '—' }}</span>
      <span class="stat-label">接入平台</span>
    </div>
    <div class="stat">
      <span class="stat-num">{{ stats.lastCollected }}</span>
      <span class="stat-label">最近采集</span>
    </div>
    <div class="stat">
      <span class="stat-num ok">{{ stats.healthy }}</span>
      <span class="stat-label">数据源正常</span>
    </div>
    <div class="stat" v-if="stats.failing">
      <span class="stat-num err">{{ stats.failing }}</span>
      <span class="stat-label">数据源异常</span>
    </div>
    <router-link to="/collection" class="stat-link">采集状态 ›</router-link>
  </div>
</template>

<script setup>
// 首页顶部数据概览条
defineProps({
  stats: { type: Object, default: () => ({}) },
})
</script>

<style scoped>
.stats-strip {
  display: flex;
  align-items: stretch;
  gap: 1px;
  background: var(--border-color);
  border: 1px solid var(--border-color);
  border-radius: var(--radius-card);
  overflow: hidden;
  margin: 0 20px 24px;
}
.stat {
  flex: 1;
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  gap: 4px;
  padding: 16px 12px;
  background: var(--bg-card);
  min-width: 0;
}
.stat-num {
  font-size: 24px;
  font-weight: 700;
  color: var(--text-primary);
  font-variant-numeric: tabular-nums;
}
.stat-num.ok {
  color: var(--color-success);
}
.stat-num.err {
  color: var(--color-error);
}
.stat-label {
  font-size: 12px;
  color: var(--text-muted);
}
.stat-link {
  flex: none;
  display: flex;
  align-items: center;
  padding: 0 18px;
  background: var(--bg-card);
  font-size: 13px;
  color: var(--color-accent);
  white-space: nowrap;
}
.stat-link:hover {
  background: var(--bg-card-hover);
}
@media (max-width: 700px) {
  .stats-strip {
    flex-wrap: wrap;
    margin: 0 0 16px;
  }
  .stat {
    flex: 1 1 40%;
  }
  .stat-link {
    flex: 1 1 100%;
    justify-content: center;
    padding: 12px;
  }
}
</style>
