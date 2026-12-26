<script setup>
// 应用根：图标符号表（整个应用只渲染一次）、全局提示、路由出口
import { RouterView } from 'vue-router'

import IconSprite from '@/components/icon_sprite.vue'
import ToastHost from '@/components/toast_host.vue'
</script>

<template>
  <IconSprite />
  <ToastHost />
  <RouterView />
</template>
