// 全局提示（toast）的状态与调用入口；渲染在 toast_host.vue，应用只挂载一次。
import { reactive } from 'vue'

const MAX_ITEMS = 5

export const toastState = reactive({ items: [] })

let seq = 0

/** 移除一条提示 */
export function dismissToast(id) {
  const index = toastState.items.findIndex((item) => item.id === id)
  if (index !== -1) toastState.items.splice(index, 1)
}

/**
 * 显示一条提示。
 * @param {string} message 文本内容
 * @param {'info'|'success'|'error'} type 类型，决定左侧色条
 * @param {number} duration 自动消失的毫秒数
 */
export function showToast(message, type = 'info', duration = 3500) {
  const id = ++seq
  // 超出上限时先移除最早的一条
  while (toastState.items.length >= MAX_ITEMS) toastState.items.shift()
  toastState.items.push({ id, message, type })
  if (duration > 0) setTimeout(() => dismissToast(id), duration)
}

export const toast = {
  info: (message) => showToast(message, 'info'),
  success: (message) => showToast(message, 'success'),
  error: (message) => showToast(message, 'error', 5000),
}
