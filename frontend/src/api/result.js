// 成绩接口（产品方案 6.2 节「成绩」）。
// 成绩查询是公开接口，只返回赛程与成绩都已发布的；录入需要权限 result.enter，且必须是本场赛程的录入裁判；
// 发布与撤回需要 result.publish；「我的成绩」需要 result.query_mine。
import request from '@/utils/request'

export const resultApi = {
  /**
   * 已发布的成绩（公开）：data = {count, next, previous, results}，一行一名运动员，带所属赛程的信息
   * （schedule_id、schedule_no、item_name、round_label 等）。同一场里按名次排列，不同场按比赛时间排列。
   * params: event_id / item_id / round / page / page_size。
   * 对外不给出学号与报名编号，只有姓名与单位；score 是按项目单位格式化后的字符串，没有成绩时为 null。
   */
  list(params) {
    return request.get('/results', { params })
  },
  /** 我的成绩：字段同上，另带自己的报名编号 registration_id。params 同上 */
  mine(params) {
    return request.get('/results/my', { params })
  },
  /**
   * 一场赛程的录入表（本场裁判与管理员可以查看）：data = 赛程的各项字段，另带
   * rank_rule / rank_rule_label / score_unit（项目的排名规则与成绩单位）与 results：
   *   [{registration_id, reg_no, name, student_no, unit, score, remark, rank, points, entered_at}]
   */
  sheet(scheduleId) {
    return request.get(`/schedules/${scheduleId}/results`)
  },
  /**
   * 录入本场成绩（只有本场赛程的录入裁判可以）：payload = {submit, results: [{registration_id, score, remark}]}。
   * score 按项目的单位传数值（径赛为秒，最多 3 位小数），弃权、犯规或没录时传 null；
   * 没给出的运动员保持原样。submit 为真时提交并自动排名（至少要有一条有效成绩），否则只是保存。
   * 比赛没结束、成绩已发布时返回 409。data = 录入表
   */
  enter(scheduleId, payload) {
    return request.post(`/schedules/${scheduleId}/results`, payload)
  },
  /** 发布成绩：只有待发布的成绩才能发布，否则 409。data = 赛程 */
  publish(scheduleId) {
    return request.patch(`/schedules/${scheduleId}/results/publish`, {})
  },
  /** 撤回成绩：只有已发布的成绩才能撤回，否则 409。撤回后由裁判重新录入。data = 赛程 */
  revoke(scheduleId) {
    return request.patch(`/schedules/${scheduleId}/results/revoke`, {})
  },
}
