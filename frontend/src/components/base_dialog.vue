<script setup>
// 对话框外壳：遮罩、标题栏、内容与底部按钮区。
// 打开后把焦点移进对话框并在内部循环（Tab / Shift+Tab），Esc 关闭，关闭后把焦点还给触发元素。
import { nextTick, onBeforeUnmount, ref, useId, watch } from 'vue'
import Icon from './base_icon.vue'

const props = defineProps({
  open: { type: Boolean, default: false },
  title: { type: String, required: true },
  // 'sm' 为窄对话框（如确认框），默认宽度用于表单
  size: { type: String, default: '' },
  // 点击遮罩是否关闭
  closeOnOverlay: { type: Boolean, default: true },
})
const emit = defineEmits(['close'])

const FOCUSABLE = 'a[href],button:not([disabled]),input:not([disabled]),select:not([disabled]),textarea:not([disabled]),[tabindex]:not([tabindex="-1"])'

const panel = ref(null)
const titleId = useId()
let lastFocused = null

function close() {
  emit('close')
}

function focusables() {
  const root = panel.value
  if (!root) return []
  return Array.from(root.querySelectorAll(FOCUSABLE)).filter((el) => el.offsetParent !== null)
}

function onKeydown(event) {
  if (event.key === 'Escape') {
    event.preventDefault()
    close()
    return
  }
  if (event.key !== 'Tab') return
  const items = focusables()
  const root = panel.value
  if (!root) return
  if (!items.length) {
    event.preventDefault()
    root.focus()
    return
  }
  const first = items[0]
  const last = items[items.length - 1]
  const active = document.activeElement
  if (event.shiftKey && (active === first || active === root)) {
    event.preventDefault()
    last.focus()
  } else if (!event.shiftKey && active === last) {
    event.preventDefault()
    first.focus()
  }
}

watch(
  () => props.open,
  async (open) => {
    document.removeEventListener('keydown', onKeydown)
    if (open) {
      lastFocused = document.activeElement
      document.addEventListener('keydown', onKeydown)
      await nextTick()
      const root = panel.value
      if (!root) return
      // 优先聚焦标记 data-autofocus 的控件，否则聚焦对话框本身
      const target = root.querySelector('[data-autofocus]') || root
      target.focus()
    } else if (lastFocused instanceof HTMLElement) {
      lastFocused.focus()
      lastFocused = null
    }
  },
  { immediate: true },
)

onBeforeUnmount(() => document.removeEventListener('keydown', onKeydown))
</script>

<template>
  <Teleport to="body">
    <Transition name="dialog">
      <div v-if="open" class="overlay" @mousedown.self="closeOnOverlay && close()">
        <div
          ref="panel"
          class="dialog"
          :class="{ 'dialog-sm': size === 'sm' }"
          role="dialog"
          aria-modal="true"
          :aria-labelledby="titleId"
          tabindex="-1"
        >
          <div class="dialog-head">
            <h2 :id="titleId" class="dialog-title">{{ title }}</h2>
            <button type="button" class="icon-btn" aria-label="关闭对话框" @click="close">
              <Icon name="x" />
            </button>
          </div>
          <div class="dialog-body"><slot /></div>
          <div v-if="$slots.footer" class="dialog-foot"><slot name="footer" /></div>
        </div>
      </div>
    </Transition>
  </Teleport>
</template>
