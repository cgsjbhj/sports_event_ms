<script setup>
// 404：没有匹配到任何路由
import { RouterLink } from 'vue-router'

import Icon from '@/components/base_icon.vue'
</script>

<template>
  <div class="state">
    <Icon name="flag" />
    <div class="state-title">页面不存在</div>
    <p>您访问的地址不存在或已被移除。</p>
    <RouterLink class="btn btn-primary" to="/">返回首页</RouterLink>
  </div>
</template>
