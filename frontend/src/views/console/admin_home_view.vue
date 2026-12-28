<script setup>
// 管理员首页（原型 admin_home.html）：数量概览、待办事项、功能入口、最新公告与当前账号。
// 数量都取自各模块的列表接口：取不到或取失败时显示「—」，不打扰用户；进入对应页面后能看到具体原因。
import { computed, onMounted, ref } from 'vue'
import { RouterLink } from 'vue-router'

import { eventApi } from '@/api/event'
import { noticeApi } from '@/api/notice'
import { registrationApi } from '@/api/registration'
import { scheduleApi } from '@/api/schedule'
import { userApi } from '@/api/user'
import BaseTag from '@/components/base_tag.vue'
import Icon from '@/components/base_icon.vue'
import NoticeStatusTag from '@/components/notice_status_tag.vue'
import { useAuthStore } from '@/stores/auth_store'
import { formatCount, formatDateWithWeekday, formatLocalDate, formatMonthDay } from '@/utils/format'
import { PERMISSION } from '@/utils/permissions'

const FINISHED = '已结束'
const PUBLISHED = '已发布'
// 赛事一次取前 100 场：接口的每页上限也是 100
const EVENT_PAGE_SIZE = 100
// 首页只列最新公告的前几条
const NOTICE_COUNT = 4

const auth = useAuthStore()
const user = computed(() => auth.user)
const today = formatDateWithWeekday()

// 入口与侧栏菜单一致：带 permission 的只在拥有该权限时显示
const ENTRIES = [
  { to: '/console/events', label: '赛事管理', icon: 'trophy', desc: '维护赛事与比赛项目', permission: PERMISSION.EVENT_MANAGE },
  { to: '/console/registrations', label: '报名审核', icon: 'clipboard', desc: '逐条通过或驳回报名', permission: PERMISSION.REGISTRATION_REVIEW },
  { to: '/console/schedules', label: '赛程编排', icon: 'calendar', desc: '编排比赛时间、场地与裁判', permission: PERMISSION.SCHEDULE_ARRANGE },
  { to: '/console/results', label: '成绩管理', icon: 'timer', desc: '确认发布成绩，导出成绩表', permission: PERMISSION.RESULT_PUBLISH },
  { to: '/console/users', label: '用户管理', icon: 'shield', desc: '维护账号并分配角色', permission: PERMISSION.USER_MANAGE },
  { to: '/console/roles', label: '角色权限', icon: 'lock', desc: '为裁判、运动员配置可用功能', permission: PERMISSION.ROLE_MANAGE },
  { to: '/console/notices', label: '公告管理', icon: 'megaphone', desc: '发布赛事通知与赛程变更', permission: PERMISSION.NOTICE_MANAGE },
]
const entries = computed(() => ENTRIES.filter((entry) => !entry.permission || auth.hasPermission(entry.permission)))

/** 数量的显示：没取到或取失败为「—」 */
function countText(value, unit = '') {
  return value === null ? '—' : `${formatCount(value)}${unit ? ` ${unit}` : ''}`
}

// ---- 数量概览 ----
// null 表示还没取到或取失败
const eventCount = ref(null)
const events = ref([])
const userCount = ref(null)
const athleteCount = ref(null)
const todayScheduleCount = ref(null)
// 今天的赛程超过一页时只取回前 100 场，已结束的场数不完整：保持 null，不显示
const finishedCount = ref(null)
const publishedCount = ref(null)
const pendingPublishCount = ref(null)

const inProgressCount = computed(() => events.value.filter((event) => event.status === '进行中').length)
const registeringCount = computed(() => events.value.filter((event) => event.status === '报名中').length)

/** 赛事列表取一次：数量概览与「赛程编排」的待办共用。返回取回的赛事，取不到时返回 null */
async function loadEvents() {
  try {
    const { data } = await eventApi.list({ page_size: EVENT_PAGE_SIZE })
    events.value = data.results
    eventCount.value = data.count
  } catch {
    // 首页的数量取不到时不打扰用户，只显示「—」
    return null
  }
  return events.value
}

async function loadUserCounts() {
  try {
    const { data } = await userApi.list({ page_size: 1 })
    userCount.value = data.count
  } catch {
    // 只显示「—」
  }
  try {
    const { data } = await userApi.list({ role: 'athlete', page_size: 1 })
    athleteCount.value = data.count
  } catch {
    // 只显示「—」
  }
}

async function loadTodaySchedules() {
  try {
    const { data } = await scheduleApi.list({ scope: 'all', date: formatLocalDate(), page_size: 100 })
    todayScheduleCount.value = data.count
    if (data.results.length >= data.count) {
      // status 是此刻的比赛状态，由服务端按时间推算，不用浏览器的时间另算
      finishedCount.value = data.results.filter((schedule) => schedule.status === FINISHED).length
    }
  } catch {
    // 只显示「—」
  }
}

/** 某种成绩状态的赛程场数；取不到时保持 null */
async function loadScheduleCount(target, params) {
  try {
    const { data } = await scheduleApi.list({ ...params, scope: 'all', page_size: 1 })
    target.value = data.count
  } catch {
    // 只显示「—」
  }
}

// ---- 待办事项 ----
// 数量为 null 表示还没取到或取失败（显示「—」）
const pendingReview = ref(null)
const pendingArrange = ref(null)

async function loadPendingReview() {
  try {
    const { data } = await registrationApi.list({ status: '待审核', page_size: 1 })
    pendingReview.value = data.count
  } catch {
    // 进入报名审核页后能看到具体原因，这里只显示「—」
  }
}

/** 编排完毕：决赛有了，并且预赛（如果有）已经把审核通过的报名排完（与赛程编排页的队列同一口径） */
function isArranged(item) {
  const progress = item?.progress
  return Boolean(
    progress?.final_arranged && (progress.prelim_heat_count === 0 || progress.prelim_pending_count === 0),
  )
}

/**
 * 没编排完的项目数：逐场看未结束、且已有报名的赛事的编排进度。
 * 赛事列表按「进行中 → 报名中 → 未开始 → 已结束」排列，未结束的都在前 100 场里。
 */
async function loadPendingArrange(eventsReady) {
  try {
    const list = await eventsReady
    // 赛事列表没取到：待办数无从算起，保持「—」
    if (!list) return
    const targets = list.filter((event) => event.status !== FINISHED && event.registration_count > 0)
    const details = await Promise.all(
      targets.map((event) => eventApi.detail(event.id, { with_progress: 1 })),
    )
    pendingArrange.value = details.reduce(
      (total, { data }) => total + data.items.filter((item) => !isArranged(item)).length,
      0,
    )
  } catch {
    pendingArrange.value = null
  }
}

// 待办事项：按权限显示；带状态筛选的链接直接落到待审核、待发布的列表
const todos = computed(() => {
  const rows = [
    {
      key: 'review',
      label: '报名审核',
      icon: 'clipboard',
      to: { path: '/console/registrations', query: { status: '待审核' } },
      permission: PERMISSION.REGISTRATION_REVIEW,
      count: pendingReview.value,
      unit: '条',
      zero: '没有待审核的报名',
    },
    {
      key: 'arrange',
      label: '赛程编排',
      icon: 'calendar',
      to: '/console/schedules',
      permission: PERMISSION.SCHEDULE_ARRANGE,
      count: pendingArrange.value,
      unit: '个项目',
      zero: '都已编排完',
    },
    {
      key: 'publish',
      label: '成绩发布',
      icon: 'timer',
      to: { path: '/console/results', query: { status: '待发布' } },
      permission: PERMISSION.RESULT_PUBLISH,
      count: pendingPublishCount.value,
      unit: '场',
      zero: '没有待发布的成绩',
    },
  ]
  return rows.filter((row) => auth.hasPermission(row.permission))
})

// ---- 最新公告 ----
const canManageNotices = computed(() => auth.hasPermission(PERMISSION.NOTICE_MANAGE))
const notices = ref([])
const noticesLoading = ref(false)

async function loadNotices() {
  noticesLoading.value = true
  try {
    const { data } = await noticeApi.list({ scope: 'all', page_size: NOTICE_COUNT })
    notices.value = data.results
  } catch {
    // 取不到时显示空状态；进入公告管理页后能看到具体原因
    notices.value = []
  } finally {
    noticesLoading.value = false
  }
}

/** 公告在公告管理页里的地址：带着编号过去，那一页直接选中它 */
function noticeTo(notice) {
  return { path: '/console/notices', query: { notice: String(notice.id) } }
}

onMounted(() => {
  const eventsReady = loadEvents()
  if (auth.hasPermission(PERMISSION.REGISTRATION_REVIEW)) loadPendingReview()
  // 今日赛程与成绩的场数要连同未发布的一起取，需要赛程编排权限
  if (auth.hasPermission(PERMISSION.SCHEDULE_ARRANGE)) {
    loadPendingArrange(eventsReady)
    loadTodaySchedules()
    loadScheduleCount(publishedCount, { result_status: PUBLISHED })
    loadScheduleCount(pendingPublishCount, { result_status: '待发布' })
  }
  if (auth.hasPermission(PERMISSION.USER_MANAGE)) loadUserCounts()
  if (canManageNotices.value) loadNotices()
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

    <div class="kpi-row">
      <div class="stat">
        <div class="stat-label">赛事</div>
        <div class="stat-value">{{ countText(eventCount, '场') }}</div>
        <div v-if="eventCount !== null" class="stat-delta">
          进行中 {{ formatCount(inProgressCount) }} · 报名中 {{ formatCount(registeringCount) }}
        </div>
      </div>
      <div class="stat">
        <div class="stat-label">注册用户</div>
        <div class="stat-value">{{ countText(userCount) }}</div>
        <div v-if="athleteCount !== null" class="stat-delta">运动员 {{ formatCount(athleteCount) }} 人</div>
      </div>
      <div class="stat">
        <div class="stat-label">今日赛程</div>
        <div class="stat-value">{{ countText(todayScheduleCount, '场') }}</div>
        <div v-if="finishedCount !== null" class="stat-delta">已结束 {{ formatCount(finishedCount) }} 场</div>
      </div>
      <div class="stat">
        <div class="stat-label">已发布成绩</div>
        <div class="stat-value">{{ countText(publishedCount, '场') }}</div>
        <div v-if="pendingPublishCount !== null" class="stat-delta">
          待发布 {{ formatCount(pendingPublishCount) }} 场
        </div>
      </div>
    </div>

    <div class="grid">
      <div class="col-7">
        <section class="card">
          <div class="card-head">
            <div><div class="card-title">待办事项</div><div class="card-sub">需要处理的业务</div></div>
            <div></div>
          </div>
          <ul class="list">
            <li v-for="todo in todos" :key="todo.key">
              <RouterLink class="row" :to="todo.to"><Icon :name="todo.icon" />{{ todo.label }}</RouterLink>
              <span class="row">
                <!-- 大于 0 用黄色标签标出；等于 0 用灰色文字说明；没取到显示「—」 -->
                <BaseTag
                  v-if="todo.count > 0"
                  :label="`${formatCount(todo.count)} ${todo.unit}`"
                  variant="warn"
                />
                <span v-else-if="todo.count === 0" class="small muted">{{ todo.zero }}</span>
                <span v-else class="small muted">—</span>
                <RouterLink class="btn btn-link btn-sm" :to="todo.to">去处理</RouterLink>
              </span>
            </li>
            <li v-if="!todos.length"><span class="muted">当前账号没有待办</span></li>
          </ul>
        </section>

        <section class="card mt16">
          <div class="card-head">
            <div><div class="card-title">功能入口</div><div class="card-sub">按当前权限显示</div></div>
            <div></div>
          </div>
          <ul class="list">
            <li v-for="entry in entries" :key="entry.to">
              <RouterLink class="row" :to="entry.to"><Icon :name="entry.icon" />{{ entry.label }}</RouterLink>
              <span class="row">
                <span class="small muted">{{ entry.desc }}</span>
                <RouterLink class="btn btn-link btn-sm" :to="entry.to">进入</RouterLink>
              </span>
            </li>
            <li v-if="!entries.length"><span class="muted">当前账号没有可进入的功能</span></li>
          </ul>
        </section>
      </div>

      <div class="col-5">
        <section v-if="canManageNotices" class="card">
          <div class="card-head">
            <div><div class="card-title">最新公告</div></div>
            <RouterLink class="btn btn-link btn-sm" to="/console/notices">公告管理</RouterLink>
          </div>
          <div v-if="noticesLoading" class="state state-compact" role="status">
            <span class="spinner" aria-hidden="true"></span>加载中…
          </div>
          <div v-else-if="!notices.length" class="state state-compact">
            <Icon name="megaphone" />
            <div class="state-title">还没有公告</div>
          </div>
          <ul v-else class="list">
            <!-- 顺序就是接口给的顺序：已发布的在前，其中置顶的在前，草稿排在最后 -->
            <li v-for="notice in notices" :key="notice.id">
              <RouterLink class="notice-item" :to="noticeTo(notice)">{{ notice.title }}</RouterLink>
              <span class="row small muted notice-side">
                <BaseTag v-if="notice.is_top === 1" label="置顶" variant="brand" />
                <NoticeStatusTag v-else :status="notice.status" />
                <span class="notice-date">
                  {{ notice.status === PUBLISHED ? formatMonthDay(notice.published_at) : '未发布' }}
                </span>
              </span>
            </li>
          </ul>
        </section>

        <section class="card" :class="{ mt16: canManageNotices }">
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
  </div>
</template>

<style scoped>
/* 原型样式表里没有的结构样式：只用已有的令牌，不新增颜色值 */

/* 小卡片里的加载与空状态：留白少一些 */
.state-compact {
  padding: 24px 16px;
}

/* 最新公告：标题过长时折行，右侧的标签与日期不被挤掉 */
.notice-item {
  min-width: 0;
  overflow-wrap: anywhere;
}

.notice-side {
  flex: none;
}

.notice-date {
  font-variant-numeric: tabular-nums;
}
</style>
