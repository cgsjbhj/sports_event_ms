<script setup>
// 公告状态标签：已发布用绿，草稿用默认灰（原型 admin_notices.html 的做法）。
// 颜色只是辅助，状态文字始终显示。
import BaseTag from './base_tag.vue'
import { NOTICE_STATUS_TAG } from '@/utils/status_labels'

defineProps({
  status: { type: String, required: true },
})
</script>

<template>
  <BaseTag :label="status" :variant="NOTICE_STATUS_TAG[status] ?? ''" />
</template>
