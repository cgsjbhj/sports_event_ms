// 登录态：Token、当前用户（含角色与权限）。持久化到 localStorage；
// 应用首次加载时若本地有 Token，先调 /auth/me 校验并刷新用户、角色与权限（产品方案 3.4 节）。
import { computed, ref } from 'vue'
import { defineStore } from 'pinia'

import { authApi } from '@/api/auth'
import { toast } from '@/components/toast'
import { homePathFor } from '@/utils/navigation'

const STORAGE_KEY = 'sports_event_ms_auth'

function readStorage() {
  try {
    const parsed = JSON.parse(localStorage.getItem(STORAGE_KEY) || 'null')
    return parsed && typeof parsed === 'object' ? parsed : {}
  } catch {
    return {}
  }
}

export const useAuthStore = defineStore('auth', () => {
  const saved = readStorage()
  const token = ref(typeof saved.token === 'string' ? saved.token : '')
  const user = ref(saved.user && typeof saved.user === 'object' ? saved.user : null)
  const permissions = ref(
    Array.isArray(saved.permissions)
      ? saved.permissions
      : Array.isArray(saved.user?.permissions)
        ? saved.user.permissions
        : [],
  )
  // 是否已用 /auth/me 校验过本地 Token；路由守卫在首次导航前等待它
  const loaded = ref(false)

  const isAuthenticated = computed(() => Boolean(token.value))
  const role = computed(() => user.value?.role || '')
  const homePath = computed(() => homePathFor(role.value))

  function persist() {
    if (token.value) {
      localStorage.setItem(
        STORAGE_KEY,
        JSON.stringify({ token: token.value, user: user.value, permissions: permissions.value }),
      )
    } else {
      localStorage.removeItem(STORAGE_KEY)
    }
  }

  /** 写入用户及其权限（登录响应与 /auth/me 的 user 都带 permissions） */
  function setUser(next) {
    user.value = next || null
    permissions.value = Array.isArray(next?.permissions) ? next.permissions : []
    persist()
  }

  function setSession(nextToken, nextUser) {
    token.value = nextToken
    setUser(nextUser)
  }

  function clear() {
    token.value = ''
    user.value = null
    permissions.value = []
    loaded.value = true
    persist()
  }

  function hasRole(...roles) {
    return roles.includes(role.value)
  }

  function hasPermission(code) {
    return permissions.value.includes(code)
  }

  async function login(username, password) {
    const { data } = await authApi.login(username, password)
    setSession(data.token, data.user)
    return data.user
  }

  /** 重新拉取当前用户（角色与权限以服务端为准） */
  async function fetchMe(options = {}) {
    const { data } = await authApi.me(options)
    setUser(data)
    return data
  }

  /**
   * 应用首次加载时校验本地 Token。Token 失效（401）则清除登录态并提示，
   * 由路由守卫决定是否跳转登录页；网络错误时保留本地登录态。
   */
  async function ensureLoaded() {
    if (loaded.value) return
    if (!token.value) {
      loaded.value = true
      return
    }
    try {
      await fetchMe({ skipAuthRedirect: true })
    } catch (error) {
      if (error.status === 401) {
        clear()
        toast.info(error.message)
      }
    } finally {
      loaded.value = true
    }
  }

  async function logout() {
    try {
      await authApi.logout()
    } catch {
      // Token 已失效等情况同样按已退出处理
    }
    clear()
  }

  return {
    token,
    user,
    permissions,
    loaded,
    isAuthenticated,
    role,
    homePath,
    hasRole,
    hasPermission,
    setSession,
    setUser,
    clear,
    login,
    fetchMe,
    ensureLoaded,
    logout,
  }
})
