// 运动员报名接口（产品方案 6.2 节「运动员报名」）。
// 提交与「我的报名」需要权限 registration.submit；报名列表与审核需要 registration.review。
import request from '@/utils/request'

export const registrationApi = {
  /**
   * 提交报名：payload = {item_ids: [...], unit?}，一次只能报同一赛事的项目；unit 是报名时填写的单位。
   * data = {reg_nos: [...]}（HTTP 201）。任何一项校验不通过时整次都不保存，返回 409，
   * data = {item_id, item_name, reason}。
   */
  submit(payload) {
    return request.post('/registrations', payload)
  },
  /** 我的报名：data = {count, next, previous, results}；params: page / page_size */
  mine(params) {
    return request.get('/registrations/my', { params })
  },
  /**
   * 报名列表：data = {count, next, previous, results}，每条带报名人的账号信息 user 与审核人。
   * params: event_id / item_id / status / keyword（姓名、学号、报名编号）/ page / page_size
   */
  list(params) {
    return request.get('/registrations', { params })
  },
  /** 审核报名：payload = {approved, remark?}；驳回时 remark 必填。已审核过的报名返回 409 */
  review(id, payload) {
    return request.patch(`/registrations/${id}/review`, payload)
  },
}
