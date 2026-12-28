<script setup>
// 控制台外壳（裁判 / 管理员，后台蓝色左侧栏；原型 shell.css 的 .app-console）。
// 进哪套界面由角色决定，界面里能做什么由权限决定：带 permission 的菜单项只在拥有该权限时显示。
import { computed } from 'vue'
import { RouterLink, RouterView, useRoute } from 'vue-router'

import Icon from '@/components/base_icon.vue'
import UserAvatar from '@/components/user_avatar.vue'
import { useAuthStore } from '@/stores/auth_store'
import { logoutAndRedirect } from '@/utils/logout'
import { PERMISSION } from '@/utils/permissions'
import { useStyleScope } from '@/utils/use_style_scope'

useStyleScope('console')

const auth = useAuthStore()
const route = useRoute()

const SUB_LABELS = { admin: '管理端', judge: '裁判端' }

// 各角色的工作台首页：进哪套界面、落在哪一页由角色决定。
// children 为真表示它下面还有子页面（成绩录入在裁判工作台的执裁赛程里进入），停在子页面时这一项仍高亮
const HOME = {
  admin: { title: '概览', item: { to: '/console', label: '首页', icon: 'home' } },
  judge: { title: '执裁', item: { to: '/console/judge', label: '裁判工作台', icon: 'home', children: true } },
}

// 只给裁判显示的入口：原型里裁判端的侧栏另有「前台首页」
const JUDGE_ONLY = [{ title: '其他', items: [{ to: '/', label: '前台首页', icon: 'megaphone' }] }]

// 功能菜单不分角色：哪个角色拥有对应权限，就给哪个角色显示
const GROUPS = [
  {
    title: '赛事运营',
    items: [
      { to: '/console/events', label: '赛事管理', icon: 'trophy', permission: PERMISSION.EVENT_MANAGE },
      { to: '/console/registrations', label: '报名审核', icon: 'clipboard', permission: PERMISSION.REGISTRATION_REVIEW },
      { to: '/console/schedules', label: '赛程编排', icon: 'calendar', permission: PERMISSION.SCHEDULE_ARRANGE },
      { to: '/console/results', label: '成绩管理', icon: 'timer', permission: PERMISSION.RESULT_PUBLISH },
    ],
  },
  {
    title: '系统',
    items: [
      { to: '/console/users', label: '用户管理', icon: 'shield', permission: PERMISSION.USER_MANAGE },
      { to: '/console/roles', label: '角色权限', icon: 'lock', permission: PERMISSION.ROLE_MANAGE },
      { to: '/console/notices', label: '公告管理', icon: 'megaphone', permission: PERMISSION.NOTICE_MANAGE },
    ],
  },
]

const subLabel = computed(() => SUB_LABELS[auth.role] || '控制台')

const menuGroups = computed(() => {
  const home = HOME[auth.role]
  const groups = home ? [{ title: home.title, items: [home.item] }] : []
  for (const group of [...GROUPS, ...(auth.role === 'judge' ? JUDGE_ONLY : [])]) {
    const items = group.items.filter((item) => !item.permission || auth.hasPermission(item.permission))
    if (items.length) groups.push({ title: group.title, items })
  }
  return groups
})
</script>

<template>
  <div class="app app-console">
    <aside class="side">
      <RouterLink class="brand" :to="auth.homePath">
        <span class="brand-mark"><Icon name="trophy" /></span>
        <span class="brand-text"><b>体育赛事管理系统</b><small>{{ subLabel }}</small></span>
      </RouterLink>

      <nav class="menu" aria-label="控制台导航">
        <template v-for="group in menuGroups" :key="group.title">
          <div class="menu-group">{{ group.title }}</div>
          <RouterLink
            v-for="item in group.items"
            :key="item.to"
            class="menu-item"
            :class="{ on: item.children && route.path.startsWith(`${item.to}/`) }"
            :to="item.to"
            exact-active-class="on"
          >
            <Icon :name="item.icon" /><span>{{ item.label }}</span>
          </RouterLink>
        </template>
      </nav>

      <div class="side-foot">
        <UserAvatar :name="auth.user?.real_name" />
        <span class="who"><b>{{ auth.user?.real_name }}</b><small>{{ auth.user?.role_name }}</small></span>
        <button type="button" class="icon-btn" title="退出登录" aria-label="退出登录" @click="logoutAndRedirect">
          <Icon name="logout" />
        </button>
      </div>
    </aside>

    <div class="main">
      <header class="topbar">
        <div class="crumb">{{ subLabel }} / <b>{{ route.meta.title }}</b></div>
      </header>
      <main class="content">
        <RouterView />
      </main>
    </div>
  </div>
</template>
