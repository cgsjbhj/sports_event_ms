<script setup>
// 赛事状态标签：进行中、报名中用品牌色，未开始、已结束用默认灰（原型 events.html 的做法）。
// 颜色只是辅助，状态文字始终显示。
import BaseTag from './base_tag.vue'

defineProps({
  status: { type: String, required: true },
})

const VARIANTS = { 进行中: 'brand', 报名中: 'brand' }
</script>

<template>
  <BaseTag :label="status" :variant="VARIANTS[status] ?? ''" />
</template>
