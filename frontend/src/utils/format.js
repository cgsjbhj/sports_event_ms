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

/** 「2026-12-26」形式的本地日期；缺省是今天 */
export function formatLocalDate(date = new Date()) {
  const pad = (n) => String(n).padStart(2, '0')
  return `${date.getFullYear()}-${pad(date.getMonth() + 1)}-${pad(date.getDate())}`
}

/**
 * 从 start 到 end 的每一天（都是「YYYY-MM-DD」），按日期升序，最多 limit 天。
 * 用来把赛事的比赛日期列成下拉选项。
 */
export function datesBetween(start, end, limit = 31) {
  if (!start || !end) return []
  const [year, month, day] = start.split('-').map(Number)
  const [endYear, endMonth, endDay] = end.split('-').map(Number)
  const days = []
  const last = new Date(endYear, endMonth - 1, endDay)
  for (
    let date = new Date(year, month - 1, day);
    date <= last && days.length < limit;
    date.setDate(date.getDate() + 1)
  ) {
    days.push(formatLocalDate(date))
  }
  return days
}

// 接口返回的日期是「YYYY-MM-DD」，时间是带 +08:00 的 ISO 字符串。下面按字符串截取来显示，
// 不经浏览器换算时区：服务器与用户都在北京时间，截取的结果就是接口给出的本地时间。

/** 「2026-11-14」：取日期部分；空值返回空串 */
export function formatDate(value) {
  return String(value ?? '').slice(0, 10)
}

/** 「09:00」：取时分；空值返回空串 */
export function formatClock(value) {
  return String(value ?? '').slice(11, 16)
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

/** 「11-13」形式的月日；不是今年时写全年份，如「2025-12-30」。空值返回空串 */
export function formatMonthDay(value) {
  const date = formatDate(value)
  if (!date) return ''
  return date.slice(0, 4) === String(new Date().getFullYear()) ? date.slice(5) : date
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

// ---- 成绩 ----
// 径赛的成绩以秒为单位保存，显示时不足 60 秒写成 11.28，达到 60 秒写成 1:48.35；
// 田赛（米）与计数类（次）的成绩直接显示。

/** 去掉小数末尾多余的 0：11.280 → 11.28，100.000 → 100 */
function trimZeros(number) {
  return String(Number(number.toFixed(3)))
}

/** 秒数写成「分:秒」：65.3 → 1:05.3，148.35 → 2:28.35（秒的整数部分补足两位） */
function minutesSeconds(seconds) {
  const minutes = Math.floor(seconds / 60)
  const [whole, fraction] = trimZeros(seconds - minutes * 60).split('.')
  const rest = whole.padStart(2, '0')
  return fraction ? `${minutes}:${rest}.${fraction}` : `${minutes}:${rest}`
}

/**
 * 成绩的显示。没有成绩时返回空串。
 *
 * @param {number|string|null} value 成绩（接口给的是去掉末尾 0 的字符串）
 * @param {string} unit 项目的成绩单位：秒、米、次
 */
export function formatScore(value, unit) {
  if (value === null || value === undefined || value === '') return ''
  if (unit !== '秒') return String(value)
  const seconds = Number(value)
  if (!Number.isFinite(seconds) || seconds < 60) return String(value)
  return minutesSeconds(seconds)
}

/**
 * 成绩录入框的解析。径赛（秒）接受 11.28 或 1:48.35（分:秒）两种写法，换算成秒；
 * 其他单位直接取数值。小数最多 3 位、整数部分最多 7 位，与后端的 DECIMAL(10,3) 一致。
 *
 * @param {string} text 输入框里的文字
 * @param {string} unit 项目的成绩单位
 * @returns {{value: number|null, error: string}} 留空时 value 为 null；不合法时 value 为 null、error 是提示文字
 */
export function parseScore(text, unit) {
  const raw = String(text ?? '').trim()
  if (!raw) return { value: null, error: '' }
  const decimal = /^\d+(?:\.\d{1,3})?$/
  const split = /^(\d+):(\d{1,2}(?:\.\d{1,3})?)$/
  let value
  if (unit === '秒' && split.test(raw)) {
    const [, minutes, seconds] = split.exec(raw)
    if (Number(seconds) >= 60) return { value: null, error: '秒数须小于 60，如 1:48.35' }
    // 按千分之一秒相加，避免浮点误差
    value = (Number(minutes) * 60000 + Math.round(Number(seconds) * 1000)) / 1000
  } else if (decimal.test(raw)) {
    value = Number(raw)
  } else {
    return {
      value: null,
      error:
        unit === '秒' ? '成绩写成 11.28 或 1:48.35，小数最多 3 位' : '成绩须是数字，小数最多 3 位',
    }
  }
  if (value >= 10_000_000) return { value: null, error: '成绩的整数部分最多 7 位' }
  return { value, error: '' }
}
