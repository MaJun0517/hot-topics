<template>
  <header class="app-header" :style="{ background: 'var(--bg-header)', boxShadow: 'var(--header-shadow)' }">
    <div class="container header-inner">
      <router-link to="/" class="logo">🔥 每日热点</router-link>
      <nav class="nav-links">
        <router-link to="/" class="nav-link">首页</router-link>
        <router-link to="/about" class="nav-link">关于</router-link>
        <router-link to="/contact" class="nav-link">联系</router-link>
      </nav>
      <button class="theme-toggle" @click="theme.toggleTheme()">
        {{ theme.theme === 'light' ? '🌙' : '☀️' }}
      </button>
    </div>
  </header>
</template>

<script setup>
import { useThemeStore } from '../stores/theme'
const theme = useThemeStore()
</script>

<style scoped>
.app-header {
  position: sticky;
  top: 0;
  z-index: 100;
  padding: 14px 0;
  transition: background 0.2s ease, box-shadow 0.2s ease;
}
.header-inner {
  display: flex;
  align-items: center;
  justify-content: space-between;
}
.logo {
  font-size: 20px;
  font-weight: 700;
  color: var(--text-primary);
}
.nav-links {
  display: flex;
  gap: 24px;
}
.nav-link {
  font-size: 14px;
  color: var(--text-secondary);
  transition: color 0.2s;
  padding: 4px 0;
}
.nav-link:hover,
.nav-link.router-link-active {
  color: var(--text-primary);
}
.theme-toggle {
  font-size: 18px;
  padding: 4px 10px;
  border-radius: 14px;
  background: var(--bg-card);
  transition: background 0.2s;
}
.theme-toggle:hover {
  background: var(--bg-card-hover);
}
</style>
