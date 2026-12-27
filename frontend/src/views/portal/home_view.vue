<script setup>
// 门户首页（原型 portal_home.html）：赛事横幅、快速入口、即将开赛。
// 赛程速览与赛事公告属于后续阶段；这里只补赛事与报名部分，数据全部来自公开的赛事列表接口。
import { computed, onMounted, ref } from 'vue'
import { RouterLink } from 'vue-router'

import { eventApi } from '@/api/event'
import Icon from '@/components/base_icon.vue'
import PortalEventTag from '@/components/portal_event_tag.vue'
import { useAuthStore } from '@/stores/auth_store'
import { formatCount, formatDate, formatDateRange } from '@/utils/format'
import { PERMISSION } from '@/utils/permissions'

const auth = useAuthStore()
const user = computed(() => auth.user)
// 「在线报名」的入口只给有在线报名权限的登录用户
const canRegister = computed(
  () => auth.isAuthenticated && auth.hasPermission(PERMISSION.REGISTRATION_SUBMIT),
)

const INTRO = '面向校园与群众性体育赛事，为管理员、裁判、运动员提供统一的线上工作平台，替代表格与纸质登记。'
const ROLE_TEXT = {
  athlete: '运动员：在线报名、查询个人赛程与成绩、查看公告。',
  judge: '裁判：查看执裁赛程，录入并提交比赛成绩。',
  admin: '管理员：维护赛事、审核报名、编排赛程、发布成绩、管理用户与公告。',
}
const features = ['在线报名与审核', '赛程编排与查询', '成绩自动排名', '公告及时通知']

const description = computed(() => (user.value ? ROLE_TEXT[user.value.role] || '' : INTRO))

const events = ref([])
// 首次取赛事是否已结束。取完之前不显示横幅，免得欢迎语先出现、随即又换成赛事
const settled = ref(false)

/** 横幅上的「当前赛事」：进行中优先，其次报名中，再次是最近开赛的未开始赛事 */
const current = computed(() => {
  for (const status of ['进行中', '报名中', '未开始']) {
    const matched = events.value
      .filter((event) => event.status === status)
      .sort((a, b) => a.start_date.localeCompare(b.start_date))
    if (matched.length) return matched[0]
  }
  return null
})

/** 即将开赛：报名中与未开始的赛事，按开始日期升序，最多 3 场 */
const upcoming = computed(() =>
  events.value
    .filter((event) => event.status === '报名中' || event.status === '未开始')
    .sort((a, b) => a.start_date.localeCompare(b.start_date))
    .slice(0, 3),
)

function eventTo(event) {
  return { name: 'event-center', query: { event: String(event.id) } }
}

function registerTo(event) {
  return { name: 'registration', query: { event: String(event.id) } }
}

function scaleText(event) {
  return event.item_count
    ? `${formatCount(event.item_count)} 个项目 · 报名 ${formatCount(event.registration_count)} 人次`
    : '项目待发布'
}

onMounted(async () => {
  try {
    const { data } = await eventApi.list({ page_size: 100 })
    events.value = data.results
  } catch {
    // 赛事取不到时首页照常可用，只是显示欢迎区
    events.value = []
  } finally {
    settled.value = true
  }
})
</script>

<template>
  <div>
    <section v-if="current" class="hero">
      <div class="hero-main">
        <h1>{{ current.name }}</h1>
        <p>
          比赛时间 {{ formatDateRange(current.start_date, current.end_date) }} · {{ current.venue || '地点待定' }}<template v-if="current.organizer"> · 主办：{{ current.organizer }}</template>
        </p>
        <div class="hero-chips">
          <span>{{ formatCount(current.item_count) }} 个项目</span>
          <span>报名 {{ formatCount(current.registration_count) }} 人次</span>
          <span>{{ current.status }}</span>
        </div>
      </div>
      <div class="hero-cta">
        <RouterLink class="btn btn-invert" :to="eventTo(current)">查看赛事</RouterLink>
        <RouterLink v-if="current.registration_open && canRegister" class="btn btn-dark" :to="registerTo(current)">
          <Icon name="send" small />在线报名
        </RouterLink>
        <!-- 裁判与管理员从门户首页进入各自的工作台，这个入口不能丢 -->
        <RouterLink v-if="user && user.role !== 'athlete'" class="btn btn-dark" :to="auth.homePath">
          <Icon name="arrow" small />进入{{ user.role_name }}工作台
        </RouterLink>
      </div>
    </section>

    <section v-else-if="settled" class="hero">
      <div class="hero-main">
        <h1>{{ user ? `${user.real_name}，欢迎回来` : '欢迎使用体育赛事管理系统' }}</h1>
        <p>{{ description }}</p>
        <div v-if="user" class="hero-chips">
          <span>角色：{{ user.role_name }}</span>
          <span v-if="user.student_no">学号：{{ user.student_no }}</span>
          <span v-if="user.unit">{{ user.unit }}</span>
        </div>
      </div>
      <div v-if="!user" class="hero-cta">
        <RouterLink class="btn btn-invert" :to="{ name: 'login' }">登录</RouterLink>
        <RouterLink class="btn btn-dark" :to="{ name: 'register' }">注册运动员账号</RouterLink>
      </div>
      <div v-else-if="user.role !== 'athlete'" class="hero-cta">
        <RouterLink class="btn btn-invert" :to="auth.homePath">
          <Icon name="arrow" small />进入{{ user.role_name }}工作台
        </RouterLink>
      </div>
    </section>

    <div class="grid">
      <section v-if="user" class="card col-6">
        <div class="card-head">
          <div><div class="card-title">我的账号</div><div class="card-sub">登录身份</div></div>
          <div></div>
        </div>
        <div class="card-body">
          <dl class="kv">
            <dt>姓名</dt><dd>{{ user.real_name }}</dd>
            <dt>角色</dt><dd>{{ user.role_name }}</dd>
            <dt>用户名</dt><dd>{{ user.username }}</dd>
            <dt>学号</dt><dd>{{ user.student_no || '—' }}</dd>
            <dt>学院 / 单位</dt><dd>{{ user.unit || '—' }}</dd>
            <dt>联系电话</dt><dd>{{ user.phone || '—' }}</dd>
          </dl>
        </div>
      </section>
      <section class="card col-6">
        <div class="card-head">
          <div><div class="card-title">系统功能</div><div class="card-sub">赛事报名、赛程编排、成绩发布，一站式在线完成</div></div>
          <div></div>
        </div>
        <ul class="list tips">
          <li v-for="item in features" :key="item"><Icon name="check" small />{{ item }}</li>
        </ul>
      </section>
    </div>

    <h3 class="section-title">快速入口</h3>
    <div class="quick-grid">
      <RouterLink class="ev" :to="{ name: 'event-center' }">
        <Icon name="trophy" /><b>赛事中心</b><span class="small muted">浏览赛事与项目</span>
      </RouterLink>
      <RouterLink v-if="canRegister" class="ev" :to="{ name: 'registration' }">
        <Icon name="clipboard" /><b>在线报名</b><span class="small muted">选项目 · 提交审核</span>
      </RouterLink>
    </div>

    <template v-if="upcoming.length">
      <h3 class="section-title">即将开赛</h3>
      <div class="ev-grid">
        <article v-for="event in upcoming" :key="event.id" class="ev">
          <div class="ev-top"><Icon :name="event.registration_open ? 'flag' : 'trophy'" /></div>
          <h3>{{ event.name }}</h3>
          <div class="ev-meta">
            <span>{{ formatDate(event.start_date) }} · {{ event.venue || '地点待定' }}</span>
            <span>{{ scaleText(event) }}</span>
          </div>
          <div class="between">
            <PortalEventTag :status="event.status" />
            <RouterLink v-if="event.registration_open" class="btn btn-primary btn-sm" :to="registerTo(event)">去报名</RouterLink>
            <RouterLink v-else class="btn btn-sm" :to="eventTo(event)">查看</RouterLink>
          </div>
        </article>
      </div>
    </template>
  </div>
</template>
