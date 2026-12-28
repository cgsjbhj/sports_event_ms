<script setup>
// 管理员首页：本阶段只有欢迎区、功能入口（按权限显示）与报名审核的待办数；数量概览、其他待办与公告属于后续阶段。
import { computed, onMounted, ref } from 'vue'
import { RouterLink } from 'vue-router'

import BaseTag from '@/components/base_tag.vue'
import Icon from '@/components/base_icon.vue'
import { registrationApi } from '@/api/registration'
import { useAuthStore } from '@/stores/auth_store'
import { formatDateWithWeekday, formatCount } from '@/utils/format'
import { PERMISSION } from '@/utils/permissions'

const auth = useAuthStore()
const user = computed(() => auth.user)
const today = formatDateWithWeekday()

// 入口与侧栏菜单一致：带 permission 的只在拥有该权限时显示；带 pendingReview 的显示待审核的报名数
const ENTRIES = [
  { to: '/console/events', label: '赛事管理', icon: 'trophy', desc: '维护赛事与比赛项目', permission: PERMISSION.EVENT_MANAGE },
  {
    to: '/console/registrations',
    label: '报名审核',
    icon: 'clipboard',
    desc: '逐条通过或驳回报名',
    permission: PERMISSION.REGISTRATION_REVIEW,
    pendingReview: true,
  },
  {
    to: '/console/schedules',
    label: '赛程编排',
    icon: 'calendar',
    desc: '编排比赛时间、场地与裁判',
    permission: PERMISSION.SCHEDULE_ARRANGE,
  },
  {
    to: '/console/results',
    label: '成绩管理',
    icon: 'timer',
    desc: '确认发布成绩，导出成绩表',
    permission: PERMISSION.RESULT_PUBLISH,
  },
  { to: '/console/users', label: '用户管理', icon: 'shield', desc: '维护账号并分配角色', permission: PERMISSION.USER_MANAGE },
  { to: '/console/roles', label: '角色权限', icon: 'lock', desc: '为裁判、运动员配置可用功能', permission: PERMISSION.ROLE_MANAGE },
]
// 报名审核的入口带着状态筛选过去，直接落到待审核的列表
const REVIEW_LINK = { path: '/console/registrations', query: { status: '待审核' } }
const entries = computed(() => ENTRIES.filter((entry) => !entry.permission || auth.hasPermission(entry.permission)))

// 待审核的报名数：null 是还没取到（不显示），小于 0 是取失败（显示「—」）
const pendingCount = ref(null)

async function loadPendingCount() {
  try {
    const { data } = await registrationApi.list({ status: '待审核', page_size: 1 })
    pendingCount.value = data.count
  } catch {
    // 首页的待办数取不到时不打扰用户，只显示「—」；进入报名审核页后能看到具体原因
    pendingCount.value = -1
  }
}

onMounted(() => {
  if (auth.hasPermission(PERMISSION.REGISTRATION_REVIEW)) loadPendingCount()
})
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
            <span class="row">
              <BaseTag
                v-if="entry.pendingReview && pendingCount > 0"
                :label="`待审核 ${formatCount(pendingCount)} 条`"
                variant="warn"
              />
              <span v-else-if="entry.pendingReview && pendingCount < 0" class="small muted">—</span>
              <span class="small muted">{{ entry.desc }}</span>
              <RouterLink class="btn btn-link btn-sm" :to="entry.pendingReview ? REVIEW_LINK : entry.to">去处理</RouterLink>
            </span>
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
