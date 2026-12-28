<script setup>
// 成绩状态标签：录入中用品牌色，待发布黄，已发布绿，已撤回红（原型 admin_results.html 的做法）。
// 颜色只是辅助，状态文字始终显示。
import BaseTag from './base_tag.vue'
import { RESULT_STATUS_TAG } from '@/utils/status_labels'

defineProps({
  status: { type: String, required: true },
})
</script>

<template>
  <BaseTag :label="status" :variant="RESULT_STATUS_TAG[status] ?? ''" />
</template>
