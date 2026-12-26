// 登录后的跳转：各角色首页与 redirect 参数的处理。
// 进入哪套界面由角色决定（产品方案 3.4 节）；角色的中文名与可选项由 GET /roles 提供，前端不写死。

// 各角色的首页
const ROLE_HOME = Object.freeze({
  athlete: '/',
  judge: '/console/judge',
  admin: '/console',
})

/** 角色首页路径；未知角色回门户首页 */
export function homePathFor(role) {
  return ROLE_HOME[role] || '/'
}

/** 登录后的跳转目标只接受站内路径（以 / 开头且不是 // 开头），否则返回空字符串 */
export function safeRedirect(value) {
  return typeof value === 'string' && value.startsWith('/') && !value.startsWith('//') ? value : ''
}
