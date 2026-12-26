<script setup>
// 门户外壳（运动员 / 观众，前台橙白，顶部横向导航；原型 shell.css 的 .app-portal）。
// 本阶段只实现首页，菜单随后续阶段补充。
import { RouterLink, RouterView } from 'vue-router'

import Icon from '@/components/base_icon.vue'
import UserAvatar from '@/components/user_avatar.vue'
import { useAuthStore } from '@/stores/auth_store'
import { logoutAndRedirect } from '@/utils/logout'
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
