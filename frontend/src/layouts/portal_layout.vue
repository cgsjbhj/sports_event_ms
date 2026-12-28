<script setup>
// 门户外壳（运动员 / 观众，前台橙白，顶部横向导航；原型 shell.css 的 .app-portal）。
// 菜单按原型的顺序排列。带权限要求的入口（在线报名、我的赛程）只给有该权限的登录用户；
// 成绩查询与赛事中心对观众开放。
import { RouterLink, RouterView } from 'vue-router'

import Icon from '@/components/base_icon.vue'
import UserAvatar from '@/components/user_avatar.vue'
import { useAuthStore } from '@/stores/auth_store'
import { logoutAndRedirect } from '@/utils/logout'
import { PERMISSION } from '@/utils/permissions'
import { useStyleScope } from '@/utils/use_style_scope'

useStyleScope('portal')

const auth = useAuthStore()
</script>

<template>
  <div class="app app-portal">
    <header class="pnav">
      <RouterLink class="brand" to="/">
        <span class="brand-mark"><Icon name="trophy" /></span>
        <span class="brand-text"><b>体育赛事管理系统</b><small>运动员 · 观众端</small></span>
      </RouterLink>
      <nav class="pmenu" aria-label="门户导航">
        <RouterLink to="/" exact-active-class="on">首页</RouterLink>
        <!-- 这几个页面用查询串记住所选赛事，所以用 active-class：查询串不同时仍算选中 -->
        <RouterLink :to="{ name: 'event-center' }" active-class="on">赛事中心</RouterLink>
        <RouterLink v-if="auth.hasPermission(PERMISSION.REGISTRATION_SUBMIT)" :to="{ name: 'registration' }" active-class="on">在线报名</RouterLink>
        <RouterLink v-if="auth.hasPermission(PERMISSION.SCHEDULE_QUERY_MINE)" :to="{ name: 'my-schedule' }" active-class="on">我的赛程</RouterLink>
        <RouterLink :to="{ name: 'results-query' }" active-class="on">成绩查询</RouterLink>
      </nav>
      <div class="pnav-actions">
        <template v-if="auth.isAuthenticated">
          <UserAvatar :name="auth.user?.real_name" />
          <span class="who"><b>{{ auth.user?.real_name }}</b><small>{{ auth.user?.unit || auth.user?.role_name }}</small></span>
          <button type="button" class="icon-btn" title="退出登录" aria-label="退出登录" @click="logoutAndRedirect">
            <Icon name="logout" />
          </button>
        </template>
        <template v-else>
          <RouterLink class="btn btn-sm" :to="{ name: 'login' }">登录</RouterLink>
          <RouterLink class="btn btn-primary btn-sm" :to="{ name: 'register' }">注册</RouterLink>
        </template>
      </div>
    </header>

    <main class="pcontent">
      <RouterView />
    </main>

    <footer class="pfoot">体育赛事管理系统</footer>
  </div>
</template>
