// 展示用的格式化函数

/** 表格里的电话掩码：保留前 3 位与后 4 位，如 139****0001；编辑对话框里显示完整号码 */
export function maskPhone(phone) {
  const value = String(phone ?? '').trim()
  if (!value) return '—'
  if (value.length <= 7) return '****'
  return `${value.slice(0, 3)}****${value.slice(-4)}`
}

/** 千分位计数，如 1286 → 1,286 */
export function formatCount(value) {
  return new Intl.NumberFormat('zh-CN').format(Number(value) || 0)
}

/** 「2026-12-26 周六」形式的中文日期 */
export function formatDateWithWeekday(date = new Date()) {
  const weekdays = ['周日', '周一', '周二', '周三', '周四', '周五', '周六']
  const pad = (n) => String(n).padStart(2, '0')
  return `${date.getFullYear()}-${pad(date.getMonth() + 1)}-${pad(date.getDate())} ${weekdays[date.getDay()]}`
}

// 接口返回的日期是「YYYY-MM-DD」，时间是带 +08:00 的 ISO 字符串。下面按字符串截取来显示，
// 不经浏览器换算时区：服务器与用户都在北京时间，截取的结果就是接口给出的本地时间。

/** 「2026-11-14」：取日期部分；空值返回空串 */
export function formatDate(value) {
  return String(value ?? '').slice(0, 10)
}

/** 「2026-11-03 10:12」：日期加时分；空值返回空串 */
export function formatDateTime(value) {
  const text = String(value ?? '')
  return text ? `${text.slice(0, 10)} ${text.slice(11, 16)}` : ''
}

/** 比赛时间：「11-14 至 11-15」，只比一天时是「11-14」，跨年时写全年份 */
export function formatDateRange(start, end) {
  if (!start) return ''
  if (!end || formatDate(end) === formatDate(start)) return formatDate(start).slice(5)
  const sameYear = start.slice(0, 4) === end.slice(0, 4)
  return sameYear ? `${start.slice(5)} 至 ${end.slice(5)}` : `${formatDate(start)} 至 ${formatDate(end)}`
}

/**
 * 报名时间的显示。截止时间设在 23:59:59（当天最后一秒；后台按日期填写时就是这样存的）时显示为「24:00」，
 * 开始时间设在 00:00:00 时只显示日期，其余显示到分。
 */
export function formatRegistrationTime(value) {
  const text = String(value ?? '')
  if (!text) return ''
  const time = text.slice(11, 19)
  if (time === '23:59:59') return `${text.slice(0, 10)} 24:00`
  if (!time || time === '00:00:00') return text.slice(0, 10)
  return formatDateTime(text)
}
