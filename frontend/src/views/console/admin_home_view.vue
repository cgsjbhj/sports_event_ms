<script setup>
// 管理员首页：本阶段只有欢迎区与功能入口（按权限显示）；数量概览、待办与公告属于后续阶段。
import { computed } from 'vue'
import { RouterLink } from 'vue-router'

import Icon from '@/components/base_icon.vue'
import { useAuthStore } from '@/stores/auth_store'
import { formatDateWithWeekday } from '@/utils/format'
import { PERMISSION } from '@/utils/permissions'

const auth = useAuthStore()
const user = computed(() => auth.user)
const today = formatDateWithWeekday()

// 入口与侧栏菜单一致：带 permission 的只在拥有该权限时显示
const ENTRIES = [
  { to: '/console/users', label: '用户管理', icon: 'shield', desc: '维护账号并分配角色', permission: PERMISSION.USER_MANAGE },
  { to: '/console/roles', label: '角色权限', icon: 'lock', desc: '为裁判、运动员配置可用功能', permission: PERMISSION.ROLE_MANAGE },
]
const entries = computed(() => ENTRIES.filter((entry) => !entry.permission || auth.hasPermission(entry.permission)))
</script>

<template>
  <div>
    <div class="page-head">
      <div>
        <h1>首页</h1>
        <p>{{ today }} · {{ user?.real_name }}（{{ user?.role_name }}）</p>
      </div>
      <div class="page-actions"></div>
    </div>

    <div class="grid">
      <section class="card col-7">
        <div class="card-head">
          <div><div class="card-title">功能入口</div><div class="card-sub">按当前权限显示</div></div>
          <div></div>
        </div>
        <ul class="list">
          <li v-for="entry in entries" :key="entry.to">
            <RouterLink class="row" :to="entry.to"><Icon :name="entry.icon" />{{ entry.label }}</RouterLink>
            <span class="row"><span class="small muted">{{ entry.desc }}</span><RouterLink class="btn btn-link btn-sm" :to="entry.to">去处理</RouterLink></span>
          </li>
          <li v-if="!entries.length"><span class="muted">当前账号没有可进入的功能</span></li>
        </ul>
      </section>

      <section class="card col-5">
        <div class="card-head">
          <div><div class="card-title">当前账号</div></div>
          <div></div>
        </div>
        <div class="card-body">
          <dl class="kv">
            <dt>姓名</dt><dd>{{ user?.real_name }}</dd>
            <dt>角色</dt><dd>{{ user?.role_name }}</dd>
            <dt>用户名</dt><dd>{{ user?.username }}</dd>
            <dt>学号</dt><dd>{{ user?.student_no || '—' }}</dd>
            <dt>学院 / 单位</dt><dd>{{ user?.unit || '—' }}</dd>
            <dt>联系电话</dt><dd>{{ user?.phone || '—' }}</dd>
          </dl>
        </div>
      </section>
    </div>
  </div>
</template>
