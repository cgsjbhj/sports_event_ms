// 赛程与成绩的状态：筛选项与标签配色。状态文字与颜色沿用原型的做法——颜色只是辅助，状态文字始终显示。

/** 比赛状态（赛程的 status）：由服务端按时间推算，前端不要用浏览器的时间另算 */
export const SCHEDULE_STATUS_OPTIONS = Object.freeze(['未开始', '进行中', '已结束'])
export const SCHEDULE_STATUS_TAG = Object.freeze({ 进行中: 'brand' })

/** 赛程是否发布（published：1 已发布，0 未发布） */
export const PUBLISH_LABEL = Object.freeze({ 1: '已发布', 0: '未发布' })
export const PUBLISH_TAG = Object.freeze({ 已发布: 'good', 未发布: 'warn' })

/** 成绩状态（赛程的 result_status）与录入时的备注 */
export const RESULT_STATUS_OPTIONS = Object.freeze(['录入中', '待发布', '已发布', '已撤回'])
export const RESULT_STATUS_TAG = Object.freeze({
  录入中: 'brand',
  待发布: 'warn',
  已发布: 'good',
  已撤回: 'crit',
})
export const REMARK_OPTIONS = Object.freeze(['正常', '弃权', '犯规'])
/** 录入备注的标签配色：正常的成绩不必标出来 */
export const REMARK_TAG = Object.freeze({ 弃权: 'warn', 犯规: 'crit' })

/** 轮次（方案 4.3 节） */
export const ROUND_OPTIONS = Object.freeze(['预赛', '决赛'])

/** 公告状态（notice.status）：原型里已发布用绿，草稿用默认灰；「置顶」另用品牌色标签 */
export const NOTICE_STATUS_OPTIONS = Object.freeze(['已发布', '草稿'])
export const NOTICE_STATUS_TAG = Object.freeze({ 已发布: 'good', 草稿: '' })
