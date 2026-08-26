<template>
  <div class="app-shell">
    <!-- 左导航 -->
    <aside class="sidebar" :class="{ collapsed: sidebarCollapsed, open: sidebarOpen }">
      <div class="sidebar-head">
        <router-link to="/" class="logo" @click="closeSidebar">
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
        <router-link to="/" class="nav-item" @click="closeSidebar">
          <Home class="nav-icon" :size="18"/><span class="nav-label">热点资讯</span>
        </router-link>
        <router-link to="/news" class="nav-item" @click="closeSidebar">
          <Newspaper class="nav-icon" :size="18"/><span class="nav-label">今日要闻</span>
        </router-link>
        <router-link to="/ai" class="nav-item" @click="closeSidebar">
          <Bot class="nav-icon" :size="18"/><span class="nav-label">AI 工作台</span>
        </router-link>

        <!-- 统一按钮：一键采集 -->
        <button class="nav-item" :class="{ collecting }" :disabled="collecting" @click="handleCollect">
          <Download class="nav-icon" :size="18"/>
          <span class="nav-label">{{ collecting ? '采集中…' : '一键采集' }}</span>
        </button>
        <!-- 统一按钮：采集状态 -->
        <router-link to="/collection" class="nav-item" @click="closeSidebar">
          <BarChart2 class="nav-icon" :size="18"/><span class="nav-label">采集状态</span>
        </router-link>
      </nav>

      <!-- 左下角设置（与导航按钮同风格） -->
      <div class="sidebar-foot">
        <button class="nav-item" @click="showSettings = true">
          <Settings class="nav-icon" :size="18"/><span class="nav-label">设置</span>
        </button>
      </div>
    </aside>

    <!-- 遮罩（移动端） -->
    <div v-if="sidebarOpen" class="sidebar-mask" @click="closeSidebar"></div>

    <div class="shell-main">
      <!-- 顶栏：分类 tab（品牌在侧边栏） -->
      <header class="topbar">
        <button class="hamburger" aria-label="菜单" @click="toggleSidebar">☰</button>

        <div v-if="['home', 'platform', 'news'].includes(route.name)" class="topbar-platforms">
          <div class="topbar-tabs">
            <button
              class="overview-tab"
              :class="{ active: route.name === 'home' }"
              @click="router.push('/')"
            >
              <span class="overview-icon">🔥</span><span>总览</span>
            </button>
            <PlatformTabs
              :platforms="hotPlatforms"
              :active-slug="route.name === 'platform' ? String(route.params.slug || '') : ''"
              compact
              @select="onPlatformSelect"
            />
            <button
              class="overview-tab"
              :class="{ active: route.name === 'news' }"
              @click="router.push('/news')"
            >
              <span class="overview-icon">📰</span><span>要闻</span>
            </button>
          </div>
        </div>

        <h1 v-else class="page-title">{{ pageTitle }}</h1>
      </header>

      <!-- 内容区（整页路由过渡已移除：异步内容下 transitionend 不触发会卡住整页 opacity 0 造成闪烁） -->
      <main class="shell-content">
        <router-view />
      </main>
    </div>

    <LoginModal :visible="showLogin" @close="showLogin = false" @switch="onSwitch" />
    <RegisterModal :visible="showRegister" @close="showRegister = false" @switch="onSwitch" />
    <PlatformModal />
    <SettingsModal
      :visible="showSettings"
      :theme="theme"
      @close="showSettings = false"
      @toggle-theme="onToggleTheme"
      @open-login="showSettings = false; showLogin = true"
      @open-register="showSettings = false; showRegister = true"
      @logout="handleLogout"
    />
  </div>
</template>

<script setup>
import { ref, computed, onMounted } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { Home, Newspaper, Bot, Download, BarChart2, Settings } from 'lucide-vue-next'
import { useAuthStore } from '../stores/auth'
import { usePlatformModal } from '../stores/platformModal'
import { refreshData, getPlatforms } from '../api'
import { toggleTheme, getTheme } from '../utils/theme'
import LoginModal from './LoginModal.vue'
import RegisterModal from './RegisterModal.vue'
import SettingsModal from './SettingsModal.vue'
import PlatformModal from './PlatformModal.vue'
import PlatformTabs from './PlatformTabs.vue'

const route = useRoute()
const router = useRouter()
const auth = useAuthStore()

const showLogin = ref(false)
const showRegister = ref(false)
const sidebarOpen = ref(false)
const theme = ref(getTheme())
const showSettings = ref(false)
const platforms = ref([])
const collecting = ref(false)
const platformModal = usePlatformModal()

// 侧栏收起（桌面端），持久化
const SIDEBAR_KEY = 'hot-topics-sidebar'
const sidebarCollapsed = ref(localStorage.getItem(SIDEBAR_KEY) === '1')
function toggleSidebarCollapsed() {
  sidebarCollapsed.value = !sidebarCollapsed.value
  localStorage.setItem(SIDEBAR_KEY, sidebarCollapsed.value ? '1' : '0')
}

const TITLES = {
  home: '总览',
  platform: '平台热榜',
  news: '今日要闻',
  'article-detail': '热点详情',
  'ai-workbench': 'AI 工作台',
  collection: '采集状态',
  'not-found': '页面未找到',
}

// 顶栏只展示热榜分类平台（news 平台归入 /news 要闻页）
const hotPlatforms = computed(() => platforms.value.filter(p => p.category === 'hot'))

const pageTitle = computed(() => {
  if (route.name === 'platform') {
    const p = platforms.value.find(x => x.slug === route.params.slug)
    return p ? `${p.name} 热榜` : '平台热榜'
  }
  return TITLES[route.name] || '热点资讯'
})

function onToggleTheme() {
  theme.value = toggleTheme()
}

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

// ---- 各平台（顶栏，首页/平台页） ----
onMounted(async () => {
  try {
    platforms.value = await getPlatforms()
  } catch (_) { /* 平台加载失败不阻塞 */ }
})
function onPlatformSelect(slug) {
  const p = hotPlatforms.value.find(x => x.slug === slug)
  if (p) platformModal.open(p)
}

// ---- 一键采集 / 刷新 ----
async function handleCollect() {
  if (collecting.value) return
  collecting.value = true
  try {
    const res = await refreshData()
    if (res.success) {
      alert(res.detail ? `${res.message} — ${res.detail}` : res.message || '采集完成')
      window.location.reload()
    } else {
      alert('采集失败：' + (res.message || '未知错误'))
    }
  } catch (e) {
    alert('采集失败：' + (e.response?.data?.message || e.message))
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
.topbar {
  position: sticky;
  top: 0;
  z-index: 10;
  display: flex;
  align-items: center;
  gap: 16px;
  padding: 10px 24px;
  background: var(--bg-header);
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
  flex: none;
}
.topbar-platforms {
  flex: 1;
  min-width: 0;
  display: flex;
  justify-content: center;
}
.topbar-tabs {
  display: inline-flex;
  align-items: center;
  gap: 8px;
  min-width: 0;
  padding: 2px 0;
  z-index: 50;              /* 最顶层：不被顶栏背景/相邻元素切割 */
  overflow-x: auto;
  scrollbar-width: none;
}
.topbar-tabs::-webkit-scrollbar {
  display: none;
}
.overview-tab {
  display: inline-flex;
  align-items: center;
  gap: 5px;
  height: 34px;             /* 固定高度，与平台 tab 统一（emoji 字形高度不同） */
  padding: 0 14px;
  border-radius: 18px;
  border: 1.5px solid var(--color-accent);
  font-size: 13px;
  font-weight: 500;
  color: var(--color-accent);
  background: var(--bg-card);
  white-space: nowrap;
  transition: all 0.15s;
  flex: none;
}
.overview-icon {
  font-size: 15px;   /* 与平台 tab 图标同尺寸，按钮高度一致 */
  line-height: 1;
}
.overview-tab:hover {
  background: var(--bg-card-hover);
}
.overview-tab.active {
  background: var(--color-accent);
  color: #fff;
}
.shell-content {
  flex: 1;
  padding: 24px;
}
.sidebar-mask {
  display: none;
}

/* 移动端：侧栏折叠抽屉（忽略收起态，显示完整） */
@media (max-width: 768px) {
  .sidebar,
  .sidebar.collapsed {
    position: fixed;
    left: 0;
    top: 0;
    bottom: 0;
    width: 168px !important;
    transform: translateX(-100%);
    transition: transform 0.25s ease;
    height: 100vh;
  }
  .sidebar.open,
  .sidebar.collapsed.open {
    transform: translateX(0);
  }
  .sidebar.collapsed .nav-label,
  .sidebar.collapsed .logo-text {
    display: inline;
  }
  .sidebar.collapsed .logo {
    display: flex;
  }
  .sidebar.collapsed .sidebar-head {
    justify-content: space-between;
  }
  .sidebar.collapsed .nav-item {
    justify-content: flex-start;
    padding: 10px 12px;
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
  .collapse-btn {
    display: none;
  }
}
</style>
