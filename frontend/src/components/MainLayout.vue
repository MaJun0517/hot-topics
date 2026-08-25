<template>
  <div class="app-shell">
    <!-- 左导航 -->
    <aside class="sidebar" :class="{ open: sidebarOpen }">
      <div class="logo">
        <router-link to="/">🔥 每日热点</router-link>
      </div>
      <nav class="side-nav">
        <router-link to="/" class="nav-item" @click="closeSidebar">
          <span class="nav-icon">🏠</span>热点浏览
        </router-link>
        <router-link to="/ai" class="nav-item" @click="closeSidebar">
          <span class="nav-icon">🤖</span>AI 工作台
        </router-link>
        <router-link to="/collection" class="nav-item" @click="closeSidebar">
          <span class="nav-icon">📊</span>采集状态
        </router-link>
      </nav>
    </aside>

    <!-- 遮罩（移动端） -->
    <div v-if="sidebarOpen" class="sidebar-mask" @click="closeSidebar"></div>

    <div class="shell-main">
      <!-- 顶栏 -->
      <header class="topbar">
        <button class="hamburger" aria-label="菜单" @click="toggleSidebar">☰</button>
        <h1 class="page-title">{{ pageTitle }}</h1>
        <div class="topbar-actions">
          <button class="btn-refresh" :disabled="refreshing" :title="refreshing ? '刷新中...' : '刷新热点数据'" @click="handleRefresh">
            {{ refreshing ? '⏳' : '🔄' }}
          </button>
          <template v-if="!auth.isLoggedIn">
            <button class="btn-auth" @click="showLogin = true">登录</button>
            <button class="btn-auth btn-auth-primary" @click="showRegister = true">注册</button>
          </template>
          <template v-else>
            <span class="user-greeting">👤 {{ auth.user?.nickname || auth.user?.username }}</span>
            <a v-if="auth.isAdmin" href="http://127.0.0.1:8000/admin/" target="_blank" class="btn-admin">⚙️ 管理</a>
            <button class="btn-auth" @click="handleLogout">退出</button>
          </template>
        </div>
      </header>

      <!-- 内容区 -->
      <main class="shell-content">
        <router-view />
      </main>
    </div>

    <LoginModal :visible="showLogin" @close="showLogin = false" @switch="onSwitch" />
    <RegisterModal :visible="showRegister" @close="showRegister = false" @switch="onSwitch" />
  </div>
</template>

<script setup>
import { ref, computed, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { useAuthStore } from '../stores/auth'
import { refreshData } from '../api'
import LoginModal from './LoginModal.vue'
import RegisterModal from './RegisterModal.vue'

const route = useRoute()
const router = useRouter()
const auth = useAuthStore()

const showLogin = ref(false)
const showRegister = ref(false)
const refreshing = ref(false)
const sidebarOpen = ref(false)

const TITLES = {
  home: '热点浏览',
  'article-detail': '热点详情',
  'ai-workbench': 'AI 工作台',
  collection: '采集状态',
  'not-found': '页面未找到',
}

const pageTitle = computed(() => TITLES[route.name] || '每日热点')

function toggleSidebar() {
  sidebarOpen.value = !sidebarOpen.value
}
function closeSidebar() {
  sidebarOpen.value = false
}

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

// 未登录点了需登录的路由（如 /ai）→ 跳首页带 ?login=1 → 弹出登录框
watch(
  () => route.query.login,
  (v) => {
    if (v === '1' && !auth.isLoggedIn) showLogin.value = true
  },
  { immediate: true }
)

// 登录成功后：若来自登录引导，自动进入工作台并清理 query
watch(
  () => auth.isLoggedIn,
  (loggedIn) => {
    if (loggedIn && route.query.login === '1') {
      showLogin.value = false
      router.replace({ name: 'ai-workbench' })
    }
  }
)
</script>

<style scoped>
.app-shell {
  display: flex;
  min-height: 100vh;
  background: var(--bg-primary);
}
.sidebar {
  width: 200px;
  flex-shrink: 0;
  background: var(--bg-card);
  border-right: 1px solid var(--border-color);
  display: flex;
  flex-direction: column;
  padding: 16px 12px;
  position: sticky;
  top: 0;
  height: 100vh;
  z-index: 20;
}
.logo {
  font-size: 18px;
  font-weight: 700;
  color: var(--text-primary);
  padding: 4px 10px 16px;
}
.side-nav {
  display: flex;
  flex-direction: column;
  gap: 4px;
  flex: 1;
}
.nav-item {
  display: flex;
  align-items: center;
  gap: 8px;
  padding: 10px 12px;
  border-radius: 10px;
  font-size: 14px;
  color: var(--text-secondary);
  transition: background 0.15s, color 0.15s;
}
.nav-item:hover {
  background: var(--bg-card-hover);
  color: var(--text-primary);
}
.nav-item.router-link-active {
  background: var(--color-accent);
  color: #fff;
  font-weight: 600;
}
.nav-icon {
  font-size: 16px;
}
.shell-main {
  flex: 1;
  min-width: 0;
  display: flex;
  flex-direction: column;
}
.topbar {
  position: sticky;
  top: 0;
  z-index: 10;
  display: flex;
  align-items: center;
  gap: 12px;
  padding: 12px 24px;
  background: var(--bg-header);
  backdrop-filter: blur(8px);
  border-bottom: 1px solid var(--border-color);
}
.hamburger {
  display: none;
  font-size: 18px;
  padding: 4px 8px;
  border-radius: 8px;
  border: 1px solid var(--border-color);
  background: var(--bg-card);
}
.page-title {
  font-size: 17px;
  font-weight: 700;
  color: var(--text-primary);
  margin: 0;
}
.topbar-actions {
  margin-left: auto;
  display: flex;
  align-items: center;
  gap: 8px;
}
.btn-refresh {
  font-size: 16px;
  padding: 4px 8px;
  border-radius: 14px;
  background: var(--bg-card);
  border: 1px solid var(--border-color);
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
  background: var(--color-accent);
  color: #fff;
  border-color: var(--color-accent);
}
.btn-auth-primary:hover {
  background: var(--color-accent-strong);
  color: #fff;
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
  background: var(--color-cyan);
  color: #fff;
  text-decoration: none;
  white-space: nowrap;
}
.shell-content {
  flex: 1;
  padding: 24px;
}
.sidebar-mask {
  display: none;
}

/* 移动端：侧栏折叠 */
@media (max-width: 768px) {
  .sidebar {
    position: fixed;
    left: 0;
    top: 0;
    bottom: 0;
    transform: translateX(-100%);
    transition: transform 0.25s ease;
    height: 100vh;
  }
  .sidebar.open {
    transform: translateX(0);
  }
  .sidebar-mask {
    display: block;
    position: fixed;
    inset: 0;
    background: rgba(23, 35, 61, 0.4);
    z-index: 15;
  }
  .hamburger {
    display: inline-block;
  }
  .shell-content {
    padding: 16px;
  }
}
</style>
