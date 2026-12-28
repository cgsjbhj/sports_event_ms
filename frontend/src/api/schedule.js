// 赛程接口（产品方案 6.2 节「赛程」）。
// 列表是公开接口，只返回已发布的赛程；编排、修改、发布、删除、结束比赛需要权限 schedule.arrange；
// 「我的赛程」需要 schedule.query_mine，「执裁赛程」需要 result.enter。
import request from '@/utils/request'

export const scheduleApi = {
  /**
   * 赛程列表（公开）：data = {count, next, previous, results}，按开始时间、组别排列。
   * params: event_id / item_id / date（比赛日）/ page / page_size。
   * 带赛程编排权限的用户加 scope=all 时连同未发布的一起返回（管理员编排页用）。
   * status 是此刻的比赛状态（未开始、进行中、已结束），由服务端按时间推算，前端不要自己算。
   */
  list(params) {
    return request.get('/schedules', { params })
  },
  /** 我的赛程：本人参加的、已发布的赛程。params: event_id / item_id / date / page / page_size */
  mine(params) {
    return request.get('/schedules/my', { params })
  },
  /** 我的执裁赛程：指派给本人的、已发布的赛程。params 同上 */
  judged(params) {
    return request.get('/schedules/judge', { params })
  },
  /**
   * 编排赛程：payload = {item_id, round, start_time, duration_minutes, venue, judge, capacity?}。
   * judge 是录入裁判的用户编号；capacity 是本场人数，不传时由服务端决定（预赛取全部候选，决赛取 8 人）。
   * data = 录入表（HTTP 201）。违反业务规则返回 409，data = {reason, schedule_id?}，
   * 时间冲突时 reason 写明对方的赛程编号。
   */
  create(payload) {
    return request.post('/schedules', payload)
  },
  /** 修改赛程的时间、时长、场地与录入裁判。已录入成绩的赛程返回 409。data = 赛程 */
  update(id, payload) {
    return request.put(`/schedules/${id}`, payload)
  },
  /** 删除赛程：已录入成绩时返回 409 */
  remove(id) {
    return request.delete(`/schedules/${id}`)
  },
  /** 发布赛程：发布后运动员、裁判与观众才能查到。data = 赛程 */
  publish(id) {
    return request.patch(`/schedules/${id}/publish`, {})
  },
  /** 提前结束比赛：管理员或本场赛程的录入裁判可以调用。data = 赛程 */
  finish(id) {
    return request.patch(`/schedules/${id}/finish`, {})
  },
}
