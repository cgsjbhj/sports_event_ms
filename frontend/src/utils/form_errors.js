// 把接口错误拆成字段级提示与表单级提示（产品方案 7.5 节）。
// 400：data 为 {字段: [消息]}，能对应到表单字段的放到字段下方，其余显示在表单上方；
// 其他错误（409 业务冲突等）：直接显示 message。网络错误已由请求拦截器统一提示。
import { nextTick } from 'vue'

/**
 * @param {Error & {code?: number, data?: unknown, network?: boolean}} error 请求封装抛出的 ApiError
 * @param {string[]} knownFields 表单里的字段名
 * @returns {{fieldErrors: Record<string, string>, formErrors: string[]}}
 */
export function splitApiError(error, knownFields) {
  const fieldErrors = {}
  const formErrors = []
  if (error.network) return { fieldErrors, formErrors }
  const data = error.data
  if (error.code === 400 && data && typeof data === 'object' && !Array.isArray(data)) {
    const known = new Set(knownFields)
    for (const [key, messages] of Object.entries(data)) {
      const list = (Array.isArray(messages) ? messages : [messages]).map(String).filter(Boolean)
      if (!list.length) continue
      if (known.has(key)) fieldErrors[key] = list.join('；')
      else formErrors.push(...list)
    }
    return { fieldErrors, formErrors }
  }
  if (error.message) formErrors.push(error.message)
  return { fieldErrors, formErrors }
}

/** 把焦点移到表单里第一个校验不通过的控件 */
export async function focusFirstInvalid(formRef) {
  await nextTick()
  formRef.value?.querySelector('[aria-invalid="true"]')?.focus()
}
