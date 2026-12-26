// 前端提交前的字段校验，规则与后端 apps/accounts/validators.py 及序列化器保持一致。
// 每条规则是一个 (value, values) => string 的函数：返回空字符串表示通过，否则返回提示文字。

// 用户名 4–20 位字母、数字或下划线
export const USERNAME_PATTERN = /^[A-Za-z0-9_]{4,20}$/
// 学号 4–20 位字母或数字
export const STUDENT_NO_PATTERN = /^[A-Za-z0-9]{4,20}$/
// 手机号，或带区号的固定电话
export const PHONE_PATTERN = /^(?:1[3-9]\d{9}|0\d{2,3}-?\d{7,8})$/

export const rules = {
  required:
    (label) =>
    (value) =>
      String(value ?? '').trim() ? '' : `请输入${label}`,
  // 下拉框的必填：未选择时提示「请选择…」
  requiredChoice:
    (label) =>
    (value) =>
      value === 0 || value ? '' : `请选择${label}`,
  pattern:
    (re, message) =>
    (value) =>
      !value || re.test(value) ? '' : message,
  minLength:
    (min, label) =>
    (value) =>
      !value || value.trim().length >= min ? '' : `${label}至少 ${min} 个字符`,
  maxLength:
    (max, label) =>
    (value) =>
      !value || value.trim().length <= max ? '' : `${label}不能超过 ${max} 个字符`,
  // 密码：8–64 位、不含空白字符、同时含字母和数字。是否必填另行判断
  password:
    () =>
    (value) => {
      if (!value) return ''
      if (value.length < 8 || value.length > 64) return '密码长度须为 8–64 位'
      if (/\s/.test(value)) return '密码不能包含空白字符'
      if (!/[A-Za-z]/.test(value) || !/\d/.test(value)) return '密码必须同时包含字母和数字'
      return ''
    },
  sameAs:
    (otherField, message) =>
    (value, values) =>
      !value || value === values[otherField] ? '' : message,
}

/**
 * 按规则校验一组字段，返回有错的字段及其提示（只含有错的项）。
 * @param {Record<string, string>} values 字段值
 * @param {Record<string, Function[]>} fieldRules 每个字段的规则列表，按顺序执行，遇到第一个错误即停止
 */
export function validateFields(values, fieldRules) {
  const errors = {}
  for (const [field, list] of Object.entries(fieldRules)) {
    for (const rule of list) {
      const message = rule(values[field], values)
      if (message) {
        errors[field] = message
        break
      }
    }
  }
  return errors
}

/** 去掉手机号里为方便阅读而输入的空格（原型示例「138 0123 6789」） */
export function normalizePhone(value) {
  return String(value ?? '').replace(/\s+/g, '')
}
