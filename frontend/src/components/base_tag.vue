<script setup>
// 状态 / 角色标签：圆点 + 文字，颜色用 theme.css 的 .tag-* 变体
// variant：''（默认灰）| 'brand' | 'good' | 'warn' | 'crit'
defineProps({
  label: { type: String, required: true },
  variant: { type: String, default: '' },
})
</script>

<template>
  <span class="tag" :class="variant ? `tag-${variant}` : ''"><i class="dot"></i>{{ label }}</span>
</template>
