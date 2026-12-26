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
