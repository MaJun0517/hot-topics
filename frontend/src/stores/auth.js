import { defineStore } from 'pinia'
import { ref, computed } from 'vue'
import { authAPI } from '../api'

export const useAuthStore = defineStore('auth', () => {
  const user = ref(null)
  const token = ref(localStorage.getItem('auth_token') || '')

  const isLoggedIn = computed(() => !!token.value && !!user.value)
  const isAdmin = computed(() => !!(user.value && user.value.is_staff))

  function setAuth(t, u) {
    token.value = t
    user.value = u
    localStorage.setItem('auth_token', t)
  }

  function clearAuth() {
    token.value = ''
    user.value = null
    localStorage.removeItem('auth_token')
  }

  async function loginAction(username, password) {
    const data = await authAPI.login(username, password)
    setAuth(data.token, data.user)
    return data
  }

  async function registerAction(fields) {
    const data = await authAPI.register(fields)
    setAuth(data.token, data.user)
    return data
  }

  async function logoutAction() {
    try {
      await authAPI.logout()
    } finally {
      clearAuth()
    }
  }

  async function fetchUser() {
    if (!token.value) return
    try {
      const u = await authAPI.me()
      user.value = u
    } catch {
      clearAuth()
    }
  }

  // 初始化时加载用户信息
  if (token.value) {
    fetchUser()
  }

  return {
    user,
    token,
    isLoggedIn,
    isAdmin,
    loginAction,
    registerAction,
    logoutAction,
    fetchUser,
  }
})
