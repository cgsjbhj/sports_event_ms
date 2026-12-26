<script setup>
// 单个图标：引用 icon_sprite.vue 里的符号，样式取 theme.css 的 .ico / .ico-sm
defineProps({
  name: { type: String, required: true },
  small: { type: Boolean, default: false },
})
</script>

<template>
  <svg class="ico" :class="{ 'ico-sm': small }" viewBox="0 0 24 24" aria-hidden="true" focusable="false">
    <use :href="`#i-${name}`"></use>
  </svg>
</template>
