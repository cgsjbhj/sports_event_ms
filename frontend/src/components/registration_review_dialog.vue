<script setup>
// 审核报名的对话框（F-10，规则 R-05）：通过时审核意见选填、默认「通过」；驳回时审核意见必填。
// 一条报名审核结束（成功，或这条报名已被别人审核过）后通知父组件关闭对话框并刷新列表。
import { computed, ref, watch } from 'vue'

import BaseDialog from './base_dialog.vue'
import FormField from './form_field.vue'
import { toast } from './toast'
import { registrationApi } from '@/api/registration'
import { focusFirstInvalid } from '@/utils/form_errors'

const REMARK_MAX_LENGTH = 200

const props = defineProps({
  open: { type: Boolean, default: false },
  // 要审核的那条报名，打开时传入
  registration: { type: Object, default: null },
  // 为真是通过，为假是驳回
  approved: { type: Boolean, default: true },
})
const emit = defineEmits(['close', 'done'])

const formRef = ref(null)
const remark = ref('')
const remarkError = ref('')
const saving = ref(false)

const title = computed(() => (props.approved ? '通过报名' : '驳回报名'))
const athleteName = computed(() => props.registration?.user.real_name ?? '')
// 对话框里写明是哪一条报名：谁报了哪个赛事的哪个项目
const summary = computed(() => {
  const registration = props.registration
  if (!registration) return ''
  return `${athleteName.value} · ${registration.event_name} · ${registration.item_name}`
})

// 打开时重置意见与提示；关闭时不重置，避免淡出动画里内容闪动
watch(
  () => props.open,
  (open) => {
    if (!open) return
    remark.value = props.approved ? '通过' : ''
    remarkError.value = ''
  },
  { immediate: true },
)

function close() {
  if (!saving.value) emit('close')
}

async function submit() {
  remarkError.value = ''
  const value = remark.value.trim()
  if (!props.approved && !value) {
    remarkError.value = '驳回时必须填写审核意见'
  } else if (value.length > REMARK_MAX_LENGTH) {
    remarkError.value = `审核意见不能超过 ${REMARK_MAX_LENGTH} 个字符`
  }
  if (remarkError.value) {
    focusFirstInvalid(formRef)
    return
  }
  saving.value = true
  try {
    // 传去掉首尾空白后的字符串，不能传 remark 这个 ref 本身：请求体序列化时会因为循环引用而失败
    await registrationApi.review(props.registration.id, { approved: props.approved, remark: value })
    toast.success(
      props.approved ? `已通过「${athleteName.value}」的报名` : `已驳回「${athleteName.value}」的报名`,
    )
  } catch (error) {
    if (error.network) {
      // 提示已由请求封装统一给出；留在对话框里，网络恢复后可以重试
      return
    }
    // 400：审核意见不合要求，留在对话框里改
    const messages = error.data?.remark
    if (error.code === 400 && Array.isArray(messages)) {
      remarkError.value = messages.join('；')
      focusFirstInvalid(formRef)
      return
    }
    // 409：这条报名已经被审核过（比如另一位管理员刚处理了它），提示后按最新数据刷新
    toast.error(error.message)
  } finally {
    saving.value = false
  }
  emit('done')
}
</script>

<template>
  <BaseDialog :open="open" :title="title" :close-on-overlay="!saving" @close="close">
    <form id="registration-review-form" ref="formRef" novalidate @submit.prevent="submit">
      <p class="sub mb12">{{ summary }}</p>
      <FormField
        label="审核意见"
        :required="!approved"
        :error="remarkError"
        :hint="approved ? '选填；留空时只记为已通过' : '必填；运动员在「我的报名」里能看到'"
      >
        <template #default="{ control }">
          <textarea v-bind="control" v-model="remark" class="input" rows="3" :maxlength="REMARK_MAX_LENGTH"></textarea>
        </template>
      </FormField>
    </form>
    <template #footer>
      <button type="button" class="btn" :disabled="saving" @click="close">取消</button>
      <button
        type="submit"
        form="registration-review-form"
        class="btn"
        :class="approved ? 'btn-primary' : 'btn-danger'"
        :disabled="saving"
      >
        {{ saving ? '提交中…' : approved ? '确认通过' : '确认驳回' }}
      </button>
    </template>
  </BaseDialog>
</template>
