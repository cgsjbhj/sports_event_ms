<script setup>
// 比赛状态标签：进行中用品牌色，未开始、已结束用默认灰（原型 judge_console.html 的做法）。
// 颜色只是辅助，状态文字始终显示。
import BaseTag from './base_tag.vue'
import { SCHEDULE_STATUS_TAG } from '@/utils/status_labels'

defineProps({
  status: { type: String, required: true },
})
</script>

<template>
  <BaseTag :label="status" :variant="SCHEDULE_STATUS_TAG[status] ?? ''" />
</template>
