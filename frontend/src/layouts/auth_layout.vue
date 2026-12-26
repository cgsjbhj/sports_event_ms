<script setup>
// 登录 / 注册页的外壳（前台橙白）：左侧品牌区 + 右侧卡片（原型 login.html / register.html）。
// 登录与注册页的品牌文案不同，由页面通过 props 传入；表单放在插槽里。
import { RouterLink, useRoute } from 'vue-router'

import Icon from '@/components/base_icon.vue'
import { useStyleScope } from '@/utils/use_style_scope'

defineProps({
  brandTitle: { type: String, required: true },
  brandText: { type: String, required: true },
  heading: { type: String, required: true },
  headingSub: { type: String, required: true },
})

useStyleScope('portal')
const route = useRoute()

const features = ['在线报名与审核', '赛程编排与查询', '成绩自动排名', '公告及时通知']
</script>

<template>
  <div class="login">
    <section class="login-brand">
      <RouterLink class="brand" to="/">
        <span class="brand-mark"><Icon name="trophy" /></span>
        <span class="brand-text"><b>体育赛事管理系统</b><small>Sports Event Management System</small></span>
      </RouterLink>
      <h1>{{ brandTitle }}</h1>
      <p>{{ brandText }}</p>
      <div class="login-feat">
        <div v-for="item in features" :key="item"><Icon name="check" small /> {{ item }}</div>
      </div>
    </section>

    <section class="login-panel">
      <div class="login-card">
        <h2>{{ heading }}</h2>
        <p class="sub small mb8">{{ headingSub }}</p>
        <nav class="tabs" aria-label="登录与注册">
          <RouterLink :to="{ name: 'login' }" :class="{ on: route.name === 'login' }" :aria-current="route.name === 'login' ? 'page' : undefined">登录</RouterLink>
          <RouterLink :to="{ name: 'register' }" :class="{ on: route.name === 'register' }" :aria-current="route.name === 'register' ? 'page' : undefined">注册</RouterLink>
        </nav>
        <slot />
      </div>
    </section>
  </div>
</template>
