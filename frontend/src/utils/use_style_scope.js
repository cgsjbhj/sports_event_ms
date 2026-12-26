// 切换配色令牌：原型用 <html data-style="portal|console"> 在两套令牌之间选择（theme.css）。
// 每个布局在挂载时把 data-style 设成自己的风格，卸载时还原，页面切换时令牌随之切换。
import { onUnmounted } from 'vue'

export function useStyleScope(style) {
  const root = document.documentElement
  const previous = root.getAttribute('data-style')
  root.setAttribute('data-style', style)
  onUnmounted(() => {
    // 只有仍是本布局设置的值时才还原，避免覆盖已经挂载的新布局
    if (root.getAttribute('data-style') === style) root.setAttribute('data-style', previous || '')
  })
}
