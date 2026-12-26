// 认证接口（产品方案 6.2 节「认证与用户」）。
// 登录、注册接口自身的 401 由页面显示，不走拦截器的「清除登录态并跳转」。
import request from '@/utils/request'

export const authApi = {
  /** 登录：用户名或学号均可；data = {token, user}，user 含 role 与 permissions */
  login(username, password) {
    return request.post('/auth/login', { username, password }, { skipAuthRedirect: true })
  },

  /** 运动员注册：data = user（HTTP 201） */
  register(payload) {
    return request.post('/auth/register', payload, { skipAuthRedirect: true })
  },

  /** 当前用户信息：data = user（含最新的角色与权限） */
  me(options = {}) {
    return request.get('/auth/me', options)
  },

  /** 退出登录：把当前 Token 加入黑名单；失败也按已退出处理 */
  logout() {
    return request.post('/auth/logout', null, { skipAuthRedirect: true })
  },
}
