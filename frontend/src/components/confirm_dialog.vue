<script setup>
// 确认框：删除等需要二次确认的操作使用；关闭视为取消。
// 确认失败时把接口返回的 message 显示在对话框里，让用户决定重试还是取消。
import BaseDialog from './base_dialog.vue'

const props = defineProps({
  open: { type: Boolean, default: false },
  title: { type: String, default: '请确认' },
  message: { type: String, required: true },
  confirmText: { type: String, default: '确定' },
  cancelText: { type: String, default: '取消' },
  // 为真时确认按钮用危险色
  danger: { type: Boolean, default: false },
  loading: { type: Boolean, default: false },
  error: { type: String, default: '' },
})
const emit = defineEmits(['confirm', 'cancel'])

function onCancel() {
  if (!props.loading) emit('cancel')
}
</script>

<template>
  <BaseDialog :open="open" :title="title" size="sm" :close-on-overlay="!loading" @close="onCancel">
    <p class="sub">{{ message }}</p>
    <p v-if="error" class="field-error mt8" role="alert">{{ error }}</p>
    <template #footer>
      <button type="button" class="btn" data-autofocus :disabled="loading" @click="onCancel">
        {{ cancelText }}
      </button>
      <button
        type="button"
        class="btn"
        :class="danger ? 'btn-danger' : 'btn-primary'"
        :disabled="loading"
        @click="emit('confirm')"
      >
        {{ loading ? '处理中…' : confirmText }}
      </button>
    </template>
  </BaseDialog>
</template>
