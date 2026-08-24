<template>
  <Teleport to="body">
    <div class="modal-overlay" v-if="visible" @click.self="$emit('close')">
      <div class="modal-card">
        <h3 class="modal-title">注册</h3>
        <form @submit.prevent="handleRegister">
          <div class="field">
            <label>用户名 <span class="required">*</span></label>
            <input v-model="username" type="text" placeholder="请输入用户名" required />
          </div>
          <div class="field">
            <label>邮箱</label>
            <input v-model="email" type="email" placeholder="请输入邮箱" />
          </div>
          <div class="field">
            <label>昵称</label>
            <input v-model="nickname" type="text" placeholder="请输入昵称" />
          </div>
          <div class="field">
            <label>密码 <span class="required">*</span></label>
            <input v-model="password" type="password" placeholder="至少6位密码" required minlength="6" />
          </div>
          <div class="field">
            <label>确认密码 <span class="required">*</span></label>
            <input v-model="password2" type="password" placeholder="再次输入密码" required />
          </div>
          <p class="error" v-if="error">{{ error }}</p>
          <button class="btn-primary" type="submit" :disabled="loading">
            {{ loading ? '注册中...' : '注册' }}
          </button>
        </form>
        <p class="switch">
          已有账号？
          <a href="#" @click.prevent="$emit('switch', 'login')">立即登录</a>
        </p>
        <button class="modal-close" @click="$emit('close')">✕</button>
      </div>
    </div>
  </Teleport>
</template>

<script setup>
import { ref } from 'vue'
import { useAuthStore } from '../stores/auth'

defineProps({ visible: Boolean })
const emit = defineEmits(['close', 'switch'])

const auth = useAuthStore()
const username = ref('')
const email = ref('')
const nickname = ref('')
const password = ref('')
const password2 = ref('')
const loading = ref(false)
const error = ref('')

async function handleRegister() {
  error.value = ''
  if (password.value !== password2.value) {
    error.value = '两次输入的密码不一致'
    return
  }
  loading.value = true
  try {
    await auth.registerAction({
      username: username.value,
      email: email.value,
      nickname: nickname.value,
      password: password.value,
    })
    emit('close')
  } catch (e) {
    const data = e.response?.data
    if (data && typeof data === 'object') {
      const msgs = []
      for (const key of Object.keys(data)) {
        msgs.push(Array.isArray(data[key]) ? data[key][0] : data[key])
      }
      error.value = msgs.join('；')
    } else {
      error.value = '注册失败，请重试'
    }
  } finally {
    loading.value = false
  }
}
</script>

<style scoped>
.modal-overlay {
  position: fixed;
  inset: 0;
  background: rgba(0, 0, 0, 0.5);
  display: flex;
  align-items: center;
  justify-content: center;
  z-index: 1000;
}
.modal-card {
  background: var(--bg-card);
  border-radius: var(--radius-card);
  padding: 32px;
  width: 90%;
  max-width: 420px;
  position: relative;
  box-shadow: var(--shadow-card-hover);
  max-height: 90vh;
  overflow-y: auto;
}
.modal-title {
  margin: 0 0 20px;
  font-size: 20px;
  color: var(--text-primary);
}
.field {
  margin-bottom: 14px;
}
.field label {
  display: block;
  font-size: 13px;
  color: var(--text-secondary);
  margin-bottom: 6px;
}
.required {
  color: #e94560;
}
.field input {
  width: 100%;
  padding: 10px 12px;
  border: 1px solid var(--border-color);
  border-radius: 8px;
  font-size: 14px;
  background: var(--bg-primary);
  color: var(--text-primary);
  outline: none;
  transition: border-color 0.2s;
  box-sizing: border-box;
}
.field input:focus {
  border-color: var(--color-accent);
}
.error {
  color: #e94560;
  font-size: 13px;
  margin-bottom: 12px;
}
.btn-primary {
  width: 100%;
  padding: 11px;
  background: var(--color-accent);
  color: #fff;
  border: none;
  border-radius: 8px;
  font-size: 15px;
  cursor: pointer;
  transition: opacity 0.2s;
}
.btn-primary:disabled {
  opacity: 0.6;
  cursor: not-allowed;
}
.btn-primary:hover:not(:disabled) {
  opacity: 0.9;
}
.switch {
  text-align: center;
  margin-top: 16px;
  font-size: 13px;
  color: var(--text-muted);
}
.switch a {
  color: var(--color-accent);
  text-decoration: none;
}
.modal-close {
  position: absolute;
  top: 14px;
  right: 14px;
  background: none;
  border: none;
  font-size: 18px;
  cursor: pointer;
  color: var(--text-muted);
  padding: 4px;
}
</style>
