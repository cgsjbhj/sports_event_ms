// 前端用来控制页面与菜单的权限码。完整的权限清单由 GET /permissions 提供，这里只列与页面入口对应的几项。
export const PERMISSION = Object.freeze({
  USER_MANAGE: 'user.manage',
  ROLE_MANAGE: 'role.manage',
  EVENT_MANAGE: 'event.manage',
  REGISTRATION_SUBMIT: 'registration.submit',
  REGISTRATION_REVIEW: 'registration.review',
  SCHEDULE_ARRANGE: 'schedule.arrange',
  SCHEDULE_QUERY_MINE: 'schedule.query_mine',
  RESULT_ENTER: 'result.enter',
  RESULT_PUBLISH: 'result.publish',
  RESULT_QUERY_MINE: 'result.query_mine',
  EXPORT_DATA: 'export.data',
  NOTICE_MANAGE: 'notice.manage',
})
