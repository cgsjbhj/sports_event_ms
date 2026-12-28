<script setup>
// 「结束比赛」的确认框：比赛提前结束时用（管理员或本场赛程的录入裁判可以操作）。
// 比赛状态置为已结束后不能改回，结束之后才能录入成绩，所以先确认。
import { ref } from 'vue'
import ConfirmDialog from './confirm_dialog.vue'
import { toast } from './toast'
import { scheduleApi } from '@/api/schedule'

const props = defineProps({
  open: { type: Boolean, default: false },
  // 要结束的赛程；关闭时为 null
  schedule: { type: Object, default: null },
})
const emit = defineEmits(['close', 'done'])

const loading = ref(false)
const error = ref('')

async function confirm() {
  if (!props.schedule) return
  loading.value = true
  error.value = ''
  try {
    const { data } = await scheduleApi.finish(props.schedule.id)
    toast.success('比赛已结束，可以录入成绩了')
    emit('done', data)
  } catch (err) {
    // 网络错误的提示已由请求封装统一给出
    if (!err.network) error.value = err.message
  } finally {
    loading.value = false
  }
}
</script>

<template>
  <ConfirmDialog
    :open="open"
    title="结束比赛"
    :message="`确定把「${schedule?.item_name || ''} · ${schedule?.round_label || ''}」置为已结束？结束之后才能录入成绩，比赛状态不能再改回。`"
    confirm-text="结束比赛"
    danger
    :loading="loading"
    :error="error"
    @confirm="confirm"
    @cancel="emit('close')"
  />
</template>
