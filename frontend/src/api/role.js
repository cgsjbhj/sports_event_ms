// 角色与权限接口（RBAC：角色拥有哪些权限可在后台配置）。
// 角色列表需要 user.manage 或 role.manage；权限清单与保存需要 role.manage。
import request from '@/utils/request'

export const roleApi = {
  /** 角色列表：data = [{id, code, name, permissions: [权限码], fixed}]，fixed 为 true 的角色固定拥有全部权限 */
  list() {
    return request.get('/roles')
  },

  /** 权限清单：data = [{id, code, name, module, sort_order}]，按 sort_order 升序 */
  listPermissions() {
    return request.get('/permissions')
  },

  /** 设置角色的权限：data = 更新后的角色；对固定角色返回 409，含未知权限码返回 400 */
  updatePermissions(code, permissions) {
    return request.put(`/roles/${code}/permissions`, { permissions })
  },
}
