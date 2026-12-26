// 用户账号维护接口（产品方案 6.2 节「认证与用户」，需要权限 user.manage）。
// 列表等接口返回的 user 对象不含 permissions，不要依赖。
import request from '@/utils/request'

export const userApi = {
  /** 用户列表：data = {count, next, previous, results}；params: role / status / keyword / page / page_size */
  list(params) {
    return request.get('/users', { params })
  },

  /** 新增用户：data = user（HTTP 201） */
  create(payload) {
    return request.post('/users', payload)
  },

  /** 修改用户（含角色分配）；password 留空表示不改密码 */
  update(id, payload) {
    return request.put(`/users/${id}`, payload)
  },

  /** 启用（1）或禁用（0） */
  setStatus(id, status) {
    return request.patch(`/users/${id}/status`, { status })
  },

  /** 删除用户 */
  remove(id) {
    return request.delete(`/users/${id}`)
  },
}
