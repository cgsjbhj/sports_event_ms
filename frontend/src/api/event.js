// 赛事与比赛项目接口（产品方案 6.2 节「赛事与项目」）。
// 列表与详情是公开接口；发布、修改、删除需要权限 event.manage。
import request from '@/utils/request'

export const eventApi = {
  /**
   * 赛事列表（公开）：data = {count, next, previous, results}；params: status / page / page_size。
   * 赛事项带 item_count、registration_count，以及现在能否报名的三项：
   *   registration_open          能否报名（布尔）
   *   registration_state         open / not_started / closed / not_open
   *   registration_closed_reason 不能报名的原因（中文），可以报名时为空串
   * 能否报名由服务端判断，前端不要用浏览器的时间另算一遍。
   */
  list(params) {
    return request.get('/events', { params })
  },
  /**
   * 赛事详情（公开）：data = 赛事 + items（比赛项目，带 registered、is_full）+ entry_limit（每人限报项数）。
   * 带 with_progress=1 时（需要赛事维护或赛程编排权限）每个比赛项目另带 progress（编排进度）。
   */
  detail(id, params) {
    return request.get(`/events/${id}`, { params })
  },
  /** 发布赛事：data = 赛事详情（HTTP 201）。status 不传时默认为未开始 */
  create(payload) {
    return request.post('/events', payload)
  },
  /** 修改赛事：status 不传表示保持原状态。保存后状态会按日期自动变更。data = 赛事详情 */
  update(id, payload) {
    return request.put(`/events/${id}`, payload)
  },
  /** 删除赛事：赛事下已有报名时返回 409 */
  remove(id) {
    return request.delete(`/events/${id}`)
  },
  /** 新增比赛项目：data = 项目（HTTP 201） */
  createItem(eventId, payload) {
    return request.post(`/events/${eventId}/items`, payload)
  },
  /** 修改比赛项目：限报人数小于已报人数时返回 409。data = 项目 */
  updateItem(itemId, payload) {
    return request.put(`/items/${itemId}`, payload)
  },
  /** 删除比赛项目：项目已有报名时返回 409 */
  removeItem(itemId) {
    return request.delete(`/items/${itemId}`)
  },
}
