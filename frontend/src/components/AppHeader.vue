<template>
  <header class="app-header" :style="{ background: 'var(--bg-header)', boxShadow: 'var(--header-shadow)' }">
    <div class="container header-inner">
      <router-link to="/" class="logo">🔥 每日热点</router-link>
      <nav class="nav-links">
        <router-link to="/" class="nav-link">首页</router-link>
        <router-link to="/about" class="nav-link">关于</router-link>
        <router-link to="/contact" class="nav-link">联系</router-link>
      </nav>
      <div class="header-actions">
        <!-- 刷新按钮 -->
        <button
          class="btn-refresh"
          @click="handleRefresh"
          :disabled="refreshing"
          :title="refreshing ? '刷新中...' : '刷新热点数据'"
        >
          {{ refreshing ? '⏳' : '🔄' }}
        </button>
        <!-- 主题切换 -->
        <button class="theme-toggle" @click="theme.toggleTheme()" :title="theme.theme === 'light' ? '切换暗色模式' : '切换亮色模式'">
          {{ theme.theme === 'light' ? '🌙' : '☀️' }}
        </button>
        <!-- 未登录：登录/注册 -->
        <template v-if="!auth.isLoggedIn">
          <button class="btn-auth" @click="showLogin = true">登录</button>
          <button class="btn-auth btn-auth-primary" @click="showRegister = true">注册</button>
        </template>
        <!-- 已登录：用户菜单 -->
        <div v-else class="user-menu">
          <span class="user-greeting">👤 {{ auth.user?.nickname || auth.user?.username }}</span>
          <a
            v-if="auth.isAdmin"
            href="http://127.0.0.1:8000/admin/"
            target="_blank"
            class="btn-admin"
          >⚙️ 管理</a>
          <button class="btn-auth" @click="handleLogout">退出</button>
        </div>
      </div>
    </div>
  </header>

  <!-- 登录弹窗 -->
  <LoginModal :visible="showLogin" @close="showLogin = false" @switch="onSwitch" />
  <!-- 注册弹窗 -->
  <RegisterModal :visible="showRegister" @close="showRegister = false" @switch="onSwitch" />
</template>

<script setup>
import { ref } from 'vue'
import { useThemeStore } from '../stores/theme'
import { useAuthStore } from '../stores/auth'
import { refreshData } from '../api'
import LoginModal from './LoginModal.vue'
import RegisterModal from './RegisterModal.vue'

const theme = useThemeStore()
const auth = useAuthStore()

const showLogin = ref(false)
const showRegister = ref(false)
const refreshing = ref(false)

function onSwitch(target) {
  if (target === 'login') {
    showRegister.value = false
    showLogin.value = true
  } else {
    showLogin.value = false
    showRegister.value = true
  }
}

async function handleRefresh() {
  refreshing.value = true
  try {
    const res = await refreshData()
    if (res.success) {
      alert(res.detail ? `${res.message} — ${res.detail}` : res.message || '刷新完成')
      window.location.reload()
    } else {
      alert('刷新失败：' + (res.message || '未知错误'))
    }
  } catch (e) {
    alert('刷新失败：' + (e.response?.data?.message || e.message))
  } finally {
    refreshing.value = false
  }
}

async function handleLogout() {
  await auth.logoutAction()
}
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
.header-actions {
  display: flex;
  align-items: center;
  gap: 8px;
}
.btn-refresh {
  font-size: 16px;
  padding: 4px 8px;
  border-radius: 14px;
  background: var(--bg-card);
  border: none;
  cursor: pointer;
  transition: background 0.2s;
}
.btn-refresh:hover:not(:disabled) {
  background: var(--bg-card-hover);
}
.btn-refresh:disabled {
  opacity: 0.6;
  cursor: not-allowed;
}
.theme-toggle {
  font-size: 18px;
  padding: 4px 10px;
  border-radius: 14px;
  background: var(--bg-card);
  border: none;
  cursor: pointer;
  transition: background 0.2s;
}
.theme-toggle:hover {
  background: var(--bg-card-hover);
}
.btn-auth {
  font-size: 13px;
  padding: 5px 14px;
  border-radius: 14px;
  border: 1px solid var(--border-color);
  background: var(--bg-card);
  color: var(--text-secondary);
  cursor: pointer;
  transition: all 0.2s;
}
.btn-auth:hover {
  color: var(--text-primary);
  border-color: var(--text-secondary);
}
.btn-auth-primary {
  background: #1a1a2e;
  color: #fff;
  border-color: #1a1a2e;
}
.btn-auth-primary:hover {
  background: #2a2a3e;
  border-color: #2a2a3e;
  color: #fff;
}
.user-menu {
  display: flex;
  align-items: center;
  gap: 8px;
}
.user-greeting {
  font-size: 13px;
  color: var(--text-primary);
  white-space: nowrap;
}
.btn-admin {
  font-size: 12px;
  padding: 4px 12px;
  border-radius: 14px;
  background: #e94560;
  color: #fff;
  text-decoration: none;
  transition: opacity 0.2s;
  white-space: nowrap;
}
.btn-admin:hover {
  opacity: 0.85;
}
</style>
