<template>
  <div v-if="visible" class="settings-overlay" @click.self="$emit('close')">
    <div class="settings-modal">
      <div class="settings-head">
        <h3>设置</h3>
        <button class="close" title="关闭" @click="$emit('close')">×</button>
      </div>

      <div class="settings-tabs">
        <button class="tab" :class="{ active: tab === 'system' }" @click="tab = 'system'">系统设置</button>
        <button class="tab" :class="{ active: tab === 'account' }" @click="tab = 'account'">账号管理</button>
      </div>

      <div class="settings-body">
        <!-- 系统设置 -->
        <div v-if="tab === 'system'" class="section">
          <div class="row">
            <span class="label">外观主题</span>
            <button class="chip" @click="$emit('toggle-theme')">
              {{ theme === 'dark' ? '🌙 深色模式' : '☀️ 浅色模式' }}
            </button>
          </div>
          <div class="row">
            <span class="label">关于</span>
            <span class="value">热点资讯平台 · 多平台聚合 + AI 分析</span>
          </div>
        </div>

        <!-- 账号管理 -->
        <div v-else class="section">
          <template v-if="auth.isLoggedIn">
            <div class="account-info">👤 {{ auth.user?.nickname || auth.user?.username }}</div>
            <div class="account-meta">已登录 · {{ auth.isAdmin ? '管理员' : '普通用户' }}</div>
            <div class="account-actions">
              <a v-if="auth.isAdmin" href="http://127.0.0.1:8000/admin/" target="_blank" class="btn admin-link">⚙️ 管理后台</a>
              <button class="btn-logout" @click="$emit('logout')">退出登录</button>
            </div>
          </template>
          <template v-else>
            <div class="account-empty">未登录。登录后可持久化个人 AI 会话与用量统计。</div>
            <div class="account-actions">
              <button class="btn" @click="$emit('open-login')">登录</button>
              <button class="btn primary" @click="$emit('open-register')">注册</button>
            </div>
          </template>
        </div>
      </div>
    </div>
  </div>
</template>

<script setup>
import { ref } from 'vue'
import { useAuthStore } from '../stores/auth'

const props = defineProps({
  visible: { type: Boolean, default: false },
  theme: { type: String, default: 'light' },
})
defineEmits(['close', 'toggle-theme', 'open-login', 'open-register', 'logout'])

const auth = useAuthStore()
const tab = ref('system')
</script>

<style scoped>
.settings-overlay {
  position: fixed;
  inset: 0;
  background: rgba(23, 35, 61, 0.45);
  z-index: 100;
  display: flex;
  align-items: center;
  justify-content: center;
}
.settings-modal {
  width: 380px;
  max-width: calc(100vw - 32px);
  background: var(--bg-card);
  border: 1px solid var(--border-color);
  border-radius: 14px;
  box-shadow: 0 16px 48px rgba(0, 0, 0, 0.2);
  overflow: hidden;
}
.settings-head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  padding: 14px 18px;
  border-bottom: 1px solid var(--border-color);
}
.settings-head h3 {
  font-size: 16px;
  font-weight: 600;
  color: var(--text-primary);
}
.close {
  font-size: 18px;
  color: var(--text-muted);
  width: 28px;
  height: 28px;
  border-radius: 8px;
  display: inline-flex;
  align-items: center;
  justify-content: center;
}
.close:hover {
  background: var(--bg-card-hover);
  color: var(--text-primary);
}
.settings-tabs {
  display: flex;
  padding: 0 18px;
  border-bottom: 1px solid var(--border-color);
}
.tab {
  padding: 10px 14px;
  font-size: 13px;
  font-weight: 500;
  color: var(--text-muted);
  border-bottom: 2px solid transparent;
}
.tab:hover {
  color: var(--text-primary);
}
.tab.active {
  color: var(--color-accent);
  border-bottom-color: var(--color-accent);
}
.settings-body {
  padding: 16px 18px 20px;
  min-height: 180px;
}
.section .row {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  padding: 10px 0;
}
.section .label {
  font-size: 13px;
  color: var(--text-secondary);
}
.section .value {
  font-size: 12px;
  color: var(--text-muted);
  text-align: right;
}
.chip {
  font-size: 13px;
  font-weight: 500;
  padding: 5px 12px;
  border-radius: 20px;
  border: 1px solid var(--border-color);
  background: var(--bg-primary);
  color: var(--text-primary);
  transition: all 0.15s;
}
.chip:hover {
  border-color: var(--color-accent);
  color: var(--color-accent);
}
.account-info {
  font-size: 15px;
  font-weight: 600;
  color: var(--text-primary);
  padding: 8px 0 2px;
}
.account-meta {
  font-size: 12px;
  color: var(--text-muted);
  margin-bottom: 14px;
}
.account-empty {
  font-size: 13px;
  color: var(--text-secondary);
  padding: 10px 0 16px;
}
.account-actions {
  display: flex;
  gap: 10px;
}
.btn {
  font-size: 13px;
  padding: 7px 18px;
  border-radius: 10px;
  border: 1px solid var(--border-color);
  background: var(--bg-card);
  color: var(--text-secondary);
  transition: all 0.15s;
}
.btn:hover {
  color: var(--text-primary);
  border-color: var(--text-secondary);
}
.btn.primary {
  background: var(--color-accent);
  color: #fff;
  border-color: var(--color-accent);
}
.btn.primary:hover {
  background: var(--color-accent-strong);
}
.btn-logout {
  font-size: 13px;
  padding: 7px 18px;
  border-radius: 10px;
  background: var(--color-error-bg);
  color: var(--color-error);
  border: 1px solid var(--color-error);
  transition: all 0.15s;
}
.btn-logout:hover {
  background: var(--color-error);
  color: #fff;
}
.admin-link {
  text-decoration: none;
  color: var(--color-cyan);
  border-color: var(--color-cyan);
}
.admin-link:hover {
  background: var(--color-cyan);
  color: #fff;
}
</style>
