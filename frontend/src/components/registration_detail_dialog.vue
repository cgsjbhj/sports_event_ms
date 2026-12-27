<script setup>
// 报名详情的只读对话框：已审核的报名点「查看」时打开，列出报名信息与审核结果。
import BaseDialog from './base_dialog.vue'
import BaseTag from './base_tag.vue'
import { formatDateTime } from '@/utils/format'

defineProps({
  open: { type: Boolean, default: false },
  // 要查看的那条报名，打开时传入
  registration: { type: Object, default: null },
})
const emit = defineEmits(['close'])

// 审核状态的标签配色（原型：待审核黄、已通过绿、已驳回红）
const STATUS_TAG = { 待审核: 'warn', 已通过: 'good', 已驳回: 'crit' }
</script>

<template>
  <BaseDialog :open="open" title="报名详情" @close="emit('close')">
    <dl v-if="registration" class="kv">
      <dt>报名编号</dt>
      <dd>
        <span class="row">
          {{ registration.reg_no }}
          <BaseTag :label="registration.status" :variant="STATUS_TAG[registration.status] ?? ''" />
        </span>
      </dd>
      <dt>姓名</dt><dd>{{ registration.user.real_name }}</dd>
      <dt>学号</dt><dd>{{ registration.user.student_no || '—' }}</dd>
      <dt>学院 / 单位</dt><dd>{{ registration.unit || registration.user.unit || '—' }}</dd>
      <dt>联系电话</dt><dd>{{ registration.user.phone || '—' }}</dd>
      <dt>赛事</dt><dd>{{ registration.event_name }}</dd>
      <dt>组别</dt><dd>{{ registration.group_name }}</dd>
      <dt>比赛项目</dt><dd>{{ registration.item_name }}</dd>
      <dt>提交时间</dt><dd>{{ formatDateTime(registration.submitted_at) }}</dd>
      <dt>审核意见</dt><dd>{{ registration.review_remark || '—' }}</dd>
      <dt>审核人</dt><dd>{{ registration.reviewer_name || '—' }}</dd>
      <dt>审核时间</dt><dd>{{ formatDateTime(registration.reviewed_at) || '—' }}</dd>
    </dl>
    <template #footer>
      <button type="button" class="btn btn-primary" data-autofocus @click="emit('close')">关闭</button>
    </template>
  </BaseDialog>
</template>

<style scoped>
/* 赛事名称、审核意见可能较长：允许在任意处换行，不撑宽对话框 */
.kv dd {
  overflow-wrap: anywhere;
}
</style>
