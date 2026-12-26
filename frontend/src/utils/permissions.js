// 前端用来控制页面与菜单的权限码。完整的权限清单由 GET /permissions 提供，这里只列与页面入口对应的几项。
export const PERMISSION = Object.freeze({
  USER_MANAGE: 'user.manage',
  ROLE_MANAGE: 'role.manage',
})
