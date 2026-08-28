<template>
  <div class="app-shell">
    <!-- 左导航 -->
    <aside class="sidebar" :class="{ collapsed: sidebarCollapsed }">
      <div class="sidebar-head">
        <router-link to="/" class="logo">
          <span class="logo-icon">🔥</span>
          <span class="logo-text nav-label">热点资讯</span>
        </router-link>
        <button class="collapse-btn" :title="sidebarCollapsed ? '展开侧栏' : '收起侧栏'" @click="toggleSidebarCollapsed">
          <svg width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2">
            <path v-if="!sidebarCollapsed" d="M15 6l-6 6 6 6"/>
            <path v-else d="M9 6l6 6-6 6"/>
          </svg>
        </button>
      </div>

      <nav class="side-nav">
        <router-link to="/" class="nav-item">
          <Home class="nav-icon" :size="18"/><span class="nav-label">热点资讯</span>
        </router-link>
        <router-link to="/ai" class="nav-item">
          <Bot class="nav-icon" :size="18"/><span class="nav-label">AI 工作台</span>
        </router-link>

        <!-- 统一按钮：一键采集 -->
        <button class="nav-item" :class="{ collecting }" :disabled="collecting" @click="handleCollect">
          <Download class="nav-icon" :size="18"/>
          <span class="nav-label">{{ collecting ? '采集中…' : '一键采集' }}</span>
        </button>
        <!-- 统一按钮：采集状态 -->
        <router-link to="/collection" class="nav-item">
          <BarChart2 class="nav-icon" :size="18"/><span class="nav-label">采集状态</span>
        </router-link>

        <!-- 平台分类（点击开对应平台热榜弹窗） -->
        <span class="side-label">平台</span>
        <button
          v-for="p in hotPlatforms"
          :key="p.slug"
          class="nav-item"
          @click="openPlatform(p)"
        >
          <component :is="platformIcon(p.slug)" :size="18" class="nav-icon" :style="{ color: p.color }" />
          <span class="nav-label">{{ p.name }}</span>
        </button>
      </nav>

      <!-- 左下角设置（与导航按钮同风格） -->
      <div class="sidebar-foot">
        <button class="nav-item" @click="showSettings = true">
          <Settings class="nav-icon" :size="18"/><span class="nav-label">设置</span>
        </button>
      </div>
    </aside>

    <div class="shell-main">
      <!-- 内容区（整页路由过渡已移除：异步内容下 transitionend 不触发会卡住整页 opacity 0 造成闪烁） -->
      <main class="shell-content" :class="{ fullbleed: route.name === 'ai-workbench' }">
        <router-view />
      </main>
    </div>

    <LoginModal :visible="showLogin" @close="showLogin = false" @switch="onSwitch" />
    <RegisterModal :visible="showRegister" @close="showRegister = false" @switch="onSwitch" />
    <!-- 平台弹窗：多开 + 可拖动（每个平台一个窗口实例） -->
    <PlatformModal
      v-for="m in platformModal.modals"
      :key="m.id"
      :platform="m.platform"
      :modal-id="m.id"
    />
    <NewsModal />
    <SettingsModal
      :visible="showSettings"
      :theme="theme"
      @close="showSettings = false"
      @toggle-theme="onToggleTheme"
      @open-login="showSettings = false; showLogin = true"
      @open-register="showSettings = false; showRegister = true"
      @logout="handleLogout"
    />

    <!-- 轻量 toast -->
    <Transition name="toast">
      <div v-if="toast" class="app-toast" :class="toast.type">{{ toast.message }}</div>
    </Transition>
  </div>
</template>

<script setup>
import { ref, computed, onMounted } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { Home, Bot, Download, BarChart2, Settings } from 'lucide-vue-next'
import { useAuthStore } from '../stores/auth'
import { usePlatformModal } from '../stores/platformModal'
import { refreshData, getPlatforms } from '../api'
import { triggerRefresh } from '../utils/refreshBus'
import { platformIcon } from '../utils/platformIcons'
import { toggleTheme, getTheme } from '../utils/theme'
import LoginModal from './LoginModal.vue'
import RegisterModal from './RegisterModal.vue'
import SettingsModal from './SettingsModal.vue'
import PlatformModal from './PlatformModal.vue'
import NewsModal from './NewsModal.vue'

const route = useRoute()
const router = useRouter()
const auth = useAuthStore()

const showLogin = ref(false)
const showRegister = ref(false)
const theme = ref(getTheme())
const showSettings = ref(false)
const collecting = ref(false)
const platforms = ref([])
const platformModal = usePlatformModal()

// 轻量 toast（一键采集反馈，替代原生 alert）
const toast = ref(null)
let toastTimer = null
function showToast(message, type = 'success') {
  toast.value = { message, type }
  clearTimeout(toastTimer)
  toastTimer = setTimeout(() => { toast.value = null }, 3200)
}

// 侧栏收起（桌面端），持久化
const SIDEBAR_KEY = 'hot-topics-sidebar'
const sidebarCollapsed = ref(localStorage.getItem(SIDEBAR_KEY) === '1')
function toggleSidebarCollapsed() {
  sidebarCollapsed.value = !sidebarCollapsed.value
  localStorage.setItem(SIDEBAR_KEY, sidebarCollapsed.value ? '1' : '0')
}

// 侧栏平台分类：只展示热榜分类平台
const hotPlatforms = computed(() => platforms.value.filter(p => p.category === 'hot'))

function openPlatform(p) {
  platformModal.open(p)
}

// 加载平台（侧栏分类用）
onMounted(async () => {
  try {
    platforms.value = await getPlatforms()
  } catch (_) { /* 平台加载失败不阻塞 */ }
})

function onToggleTheme() {
  theme.value = toggleTheme()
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

// ---- 一键采集 / 刷新 ----
async function handleCollect() {
  if (collecting.value) return
  collecting.value = true
  try {
    const res = await refreshData()
    if (res.success) {
      showToast(res.detail ? `${res.message} — ${res.detail}` : res.message || '采集完成')
      triggerRefresh()  // 首页 watch 后后台重拉数据，不整页 reload
      if (route.name !== 'home') router.push('/')
    } else {
      showToast('采集失败：' + (res.message || '未知错误'), 'error')
    }
  } catch (e) {
    showToast('采集失败：' + (e.response?.data?.message || e.message), 'error')
  } finally {
    collecting.value = false
  }
}

async function handleLogout() {
  showSettings.value = false
  await auth.logoutAction()
}
</script>

<style scoped>
.app-shell {
  display: flex;
  min-height: 100vh;
  background: var(--bg-primary);
}
.sidebar {
  width: 168px;
  flex-shrink: 0;
  background: var(--bg-card);
  border-right: 1px solid var(--border-color);
  display: flex;
  flex-direction: column;
  padding: 0 12px;
  position: sticky;
  top: 0;
  height: 100vh;
  z-index: 20;
  transition: width 0.2s ease;
}
.sidebar.collapsed {
  width: 64px;
}
.sidebar-head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 4px;
  padding: 16px 4px 16px 12px; /* logo 与导航项左边距(12px)对齐 */
}
.sidebar.collapsed .sidebar-head {
  justify-content: flex-end; /* 收起时 logo 隐藏，展开箭头靠右 */
  padding-left: 4px;
}
.sidebar.collapsed .logo {
  display: none; /* 收起时隐藏火苗 logo */
}
.logo {
  display: flex;
  align-items: center;
  gap: 8px;
  font-size: 17px;
  font-weight: 700;
  color: var(--text-primary);
  overflow: hidden;
  white-space: nowrap;
}
.sidebar.collapsed .logo {
  justify-content: center;
}
.collapse-btn {
  flex: none;
  width: 26px;
  height: 26px;
  border-radius: 8px;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  color: var(--text-muted);
  transition: all 0.15s;
}
.collapse-btn:hover {
  background: var(--bg-card-hover);
  color: var(--text-primary);
}
.side-nav {
  display: flex;
  flex-direction: column;
  gap: 4px;
  flex: 1;
  min-height: 0;
  overflow-y: auto;   /* 导航项多时可滚动（含平台分类） */
}
/* 侧栏分组标签（平台分类） */
.side-label {
  font-size: 11px;
  color: var(--text-muted);
  padding: 14px 12px 4px;
  white-space: nowrap;
  overflow: hidden;
  flex: none;
}
.sidebar.collapsed .side-label {
  padding: 12px 0 4px;
  text-align: center;
  font-size: 10px;
}
.nav-item {
  display: flex;
  align-items: center;
  gap: 10px;
  width: 100%;
  padding: 10px 12px;
  border-radius: 10px;
  font-size: 14px;
  color: var(--text-secondary);
  transition: background 0.15s, color 0.15s;
  white-space: nowrap;
  overflow: hidden;
  text-align: left;
}
.nav-item:hover:not(:disabled) {
  background: var(--bg-card-hover);
  color: var(--text-primary);
}
.nav-item.router-link-active {
  background: var(--color-accent);
  color: #fff;
  font-weight: 600;
}
.nav-item:disabled {
  opacity: 0.7;
  cursor: not-allowed;
}
.nav-icon {
  font-size: 16px;
  flex: none;
  width: 20px;
  text-align: center;
}
/* 侧栏收起态：隐藏文字 */
.sidebar.collapsed .nav-label,
.sidebar.collapsed .logo-text {
  display: none;
}
.sidebar.collapsed .nav-item {
  justify-content: center;
  padding: 10px 0;
}
/* 左下角设置（与导航按钮同风格） */
.sidebar-foot {
  border-top: 1px solid var(--border-color);
  padding: 8px 0;
}

.shell-main {
  flex: 1;
  min-width: 0;
  display: flex;
  flex-direction: column;
}
.shell-content {
  flex: 1;
  padding: 24px 0 24px 16px; /* 左留边（贴侧栏），右零边距 → 内容延伸到滚动条/屏幕右缘 */
}
/* AI 工作台全屏铺满：去掉四周留白 */
.shell-content.fullbleed {
  padding: 0;
}

/* 轻量 toast（右上角，一键采集反馈） */
.app-toast {
  position: fixed;
  top: 16px;
  right: 20px;
  z-index: 300;
  max-width: 400px;
  background: var(--bg-card);
  border: 1px solid var(--border-color);
  border-left: 3px solid var(--color-success);
  border-radius: 10px;
  padding: 12px 16px;
  font-size: 13px;
  color: var(--text-primary);
  box-shadow: var(--shadow-card-hover);
}
.app-toast.error {
  border-left-color: var(--color-error);
}
.toast-enter-active,
.toast-leave-active {
  transition: opacity 0.25s ease, transform 0.25s ease;
}
.toast-enter-from,
.toast-leave-to {
  opacity: 0;
  transform: translateY(-8px);
}
</style>
