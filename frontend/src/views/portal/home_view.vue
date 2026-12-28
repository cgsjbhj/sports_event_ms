<script setup>
// 门户首页（原型 portal_home.html）：赛事横幅、赛程速览、赛事公告、快速入口、即将开赛。
// 数据全部来自公开的赛事列表、赛程列表与公告列表接口。
import { computed, onMounted, ref, watch } from 'vue'
import { RouterLink } from 'vue-router'

import { eventApi } from '@/api/event'
import { noticeApi } from '@/api/notice'
import { scheduleApi } from '@/api/schedule'
import Icon from '@/components/base_icon.vue'
import BasePagination from '@/components/base_pagination.vue'
import BaseTag from '@/components/base_tag.vue'
import NoticeDetailDialog from '@/components/notice_detail_dialog.vue'
import NoticeListDialog from '@/components/notice_list_dialog.vue'
import PortalEventTag from '@/components/portal_event_tag.vue'
import ScheduleStatusTag from '@/components/schedule_status_tag.vue'
import { useAuthStore } from '@/stores/auth_store'
import {
  datesBetween,
  formatClock,
  formatCount,
  formatDate,
  formatDateRange,
  formatLocalDate,
  formatMonthDay,
} from '@/utils/format'
import { PERMISSION } from '@/utils/permissions'

const auth = useAuthStore()
const user = computed(() => auth.user)
// 「在线报名」的入口只给有在线报名权限的登录用户，「我的赛程」同理
const canRegister = computed(
  () => auth.isAuthenticated && auth.hasPermission(PERMISSION.REGISTRATION_SUBMIT),
)
const canViewMySchedule = computed(
  () => auth.isAuthenticated && auth.hasPermission(PERMISSION.SCHEDULE_QUERY_MINE),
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

// ---- 赛程速览（F-14：观众查询已发布的赛程）----
// 按赛事与比赛日查看已发布的赛程。缺省看当前赛事（没有时看列表里的第一场）：
// 今天在它的比赛日期内就看今天，否则看第一个比赛日。
const SCHEDULE_PAGE_SIZE = 8
const today = formatLocalDate()

const scheduleEventId = ref(0)
const scheduleDate = ref('')
const schedulePage = ref(1)
const schedules = ref([])
const scheduleCount = ref(0)
const scheduleLoading = ref(false)
const scheduleError = ref('')

const scheduleEvent = computed(() => events.value.find((event) => event.id === scheduleEventId.value))
const dateOptions = computed(() =>
  datesBetween(scheduleEvent.value?.start_date, scheduleEvent.value?.end_date),
)

// 请求序号：快速切换赛事或比赛日时只采用最后一次请求的结果
let scheduleRequest = 0

async function loadSchedules() {
  if (!scheduleEventId.value || !scheduleDate.value) return
  const request = ++scheduleRequest
  scheduleLoading.value = true
  scheduleError.value = ''
  try {
    const { data } = await scheduleApi.list({
      event_id: scheduleEventId.value,
      date: scheduleDate.value,
      page: schedulePage.value,
      page_size: SCHEDULE_PAGE_SIZE,
    })
    // 期间又切换过：丢弃这次过期的响应
    if (request !== scheduleRequest) return
    schedules.value = data.results
    scheduleCount.value = data.count
  } catch (error) {
    if (request !== scheduleRequest) return
    schedules.value = []
    scheduleCount.value = 0
    scheduleError.value = error.message
  } finally {
    if (request === scheduleRequest) scheduleLoading.value = false
  }
}

// 换了赛事：比赛日换成它缺省查看的那一天（今天或第一个比赛日）
watch(scheduleEventId, (id) => {
  const event = events.value.find((item) => item.id === id)
  if (event) {
    scheduleDate.value = today >= event.start_date && today <= event.end_date ? today : event.start_date
  }
})

watch(
  () => [scheduleEventId.value, scheduleDate.value],
  () => {
    schedulePage.value = 1
    loadSchedules()
  },
)

function changeSchedulePage(next) {
  schedulePage.value = next
  loadSchedules()
}

// ---- 赛事公告（F-21：各角色在首页查看公告）----
// 只列已发布的公告，置顶的在前、其余按发布时间倒序，顺序由服务端给出，这里不另排；
// 点标题看全文，公告总数超过下面列出的条数时另有「全部公告」。
const NOTICE_PAGE_SIZE = 4
const notices = ref([])
const noticeCount = ref(0)
const noticeLoading = ref(false)
const noticeError = ref('')
// 要看详情的公告（列表项）；null 表示详情对话框关着
const noticeTarget = ref(null)
// 「全部公告」对话框是否打开
const allNoticesOpen = ref(false)

async function loadNotices() {
  noticeLoading.value = true
  noticeError.value = ''
  try {
    const { data } = await noticeApi.list({ page_size: NOTICE_PAGE_SIZE })
    notices.value = data.results
    noticeCount.value = data.count
  } catch (error) {
    // 公告取不到时首页照常可用，只是这一块提示重试
    notices.value = []
    noticeCount.value = 0
    noticeError.value = error.message
  } finally {
    noticeLoading.value = false
  }
}

onMounted(() => {
  // 公告与赛事列表并行加载：赛程速览不必等公告
  loadNotices()
  loadEvents()
})

async function loadEvents() {
  try {
    const { data } = await eventApi.list({ page_size: 100 })
    events.value = data.results
  } catch {
    // 赛事取不到时首页照常可用，只是显示欢迎区
    events.value = []
  } finally {
    settled.value = true
  }
  // 赛程速览缺省看当前赛事，没有当前赛事时看列表里的第一场
  scheduleEventId.value = current.value?.id || events.value[0]?.id || 0
}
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

    <!-- 原型里这两块并排：赛程速览占 8 列，赛事公告占 4 列；没有赛程速览时公告占满一行 -->
    <div class="grid mb16">
      <section v-if="scheduleEvent" class="card col-8">
        <div class="card-head">
          <div>
            <div class="card-title">赛程速览</div>
            <div class="card-sub">已发布的赛程，按开始时间排列</div>
          </div>
          <div class="row schedule-picks">
            <select v-model="scheduleEventId" class="select schedule-pick" aria-label="按赛事查看赛程">
              <option v-for="event in events" :key="event.id" :value="event.id">{{ event.name }}</option>
            </select>
            <select v-model="scheduleDate" class="select schedule-pick" aria-label="按比赛日查看赛程">
              <option v-for="day in dateOptions" :key="day" :value="day">{{ day }}</option>
            </select>
          </div>
        </div>

        <div v-if="scheduleLoading && !schedules.length" class="state" role="status">
          <span class="spinner" aria-hidden="true"></span>加载中…
        </div>
        <div v-else-if="scheduleError" class="state">
          <Icon name="refresh" />
          <div class="state-title">赛程加载失败</div>
          <p>{{ scheduleError }}</p>
          <button type="button" class="btn" @click="loadSchedules">重试</button>
        </div>
        <div v-else-if="!schedules.length" class="state">
          <Icon name="calendar" />
          <div class="state-title">
            {{ scheduleDate === today ? '今天没有已发布的赛程' : '这个比赛日还没有发布赛程' }}
          </div>
          <p>管理员发布赛程后会显示在这里。</p>
        </div>
        <div v-else class="table-wrap" :aria-busy="scheduleLoading">
          <table class="tbl">
            <thead>
              <tr>
                <th scope="col">时间</th>
                <th scope="col">项目</th>
                <th scope="col">组别</th>
                <th scope="col">轮次</th>
                <th scope="col">场地</th>
                <th scope="col">状态</th>
              </tr>
            </thead>
            <tbody>
              <tr v-for="schedule in schedules" :key="schedule.id">
                <td class="num">{{ formatClock(schedule.start_time) }}</td>
                <td>{{ schedule.item_name }}</td>
                <td>{{ schedule.group_name }}</td>
                <td>{{ schedule.round_label }}</td>
                <td>{{ schedule.venue }}</td>
                <td><ScheduleStatusTag :status="schedule.status" /></td>
              </tr>
            </tbody>
          </table>
        </div>

        <div v-if="!scheduleLoading && !scheduleError && schedules.length" class="pager">
          <span>共 {{ formatCount(scheduleCount) }} 场</span>
          <BasePagination
            :page="schedulePage"
            :page-size="SCHEDULE_PAGE_SIZE"
            :total="scheduleCount"
            @change="changeSchedulePage"
          />
        </div>
      </section>

      <!-- 运动员与观众在这里看公告；裁判经侧栏的「前台首页」也到这里看 -->
      <section class="card" :class="scheduleEvent ? 'col-4' : 'col-12'">
        <div class="card-head">
          <div>
            <div class="card-title">赛事公告</div>
            <div class="card-sub">管理员发布 · 最新 {{ NOTICE_PAGE_SIZE }} 条 · 置顶在前</div>
          </div>
          <button
            v-if="noticeCount > NOTICE_PAGE_SIZE"
            type="button"
            class="btn btn-link btn-sm"
            @click="allNoticesOpen = true"
          >全部公告</button>
          <div v-else></div>
        </div>

        <div v-if="noticeLoading && !notices.length" class="state" role="status">
          <span class="spinner" aria-hidden="true"></span>加载中…
        </div>
        <div v-else-if="noticeError" class="state">
          <Icon name="refresh" />
          <div class="state-title">公告加载失败</div>
          <p>{{ noticeError }}</p>
          <button type="button" class="btn" @click="loadNotices">重试</button>
        </div>
        <div v-else-if="!notices.length" class="state">
          <Icon name="megaphone" />
          <div class="state-title">暂无公告</div>
          <p>管理员发布公告后会显示在这里。</p>
        </div>
        <ul v-else class="list notice-list">
          <li v-for="notice in notices" :key="notice.id">
            <button type="button" class="notice-item" @click="noticeTarget = notice">
              <BaseTag v-if="notice.is_top === 1" label="置顶" variant="brand" />
              <span class="notice-heading">{{ notice.title }}</span>
            </button>
            <span class="small muted notice-date">{{ formatMonthDay(notice.published_at) }}</span>
          </li>
        </ul>
      </section>
    </div>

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
      <RouterLink v-if="canViewMySchedule" class="ev" :to="{ name: 'my-schedule' }">
        <Icon name="calendar" /><b>我的赛程</b><span class="small muted">个人参赛日程</span>
      </RouterLink>
      <RouterLink class="ev" :to="{ name: 'results-query' }">
        <Icon name="medal" /><b>成绩查询</b><span class="small muted">排名与个人成绩</span>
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

    <NoticeDetailDialog
      :open="Boolean(noticeTarget)"
      :notice="noticeTarget"
      @close="noticeTarget = null"
    />
    <NoticeListDialog :open="allNoticesOpen" @close="allNoticesOpen = false" />
  </div>
</template>

<style scoped>
/* 原型样式表里没有的结构样式：只用已有的令牌，不新增颜色值 */
.schedule-picks {
  flex-wrap: wrap;
}
.schedule-pick {
  width: 220px;
  flex: none;
}
@media (max-width:1100px) {
  .schedule-picks {
    flex-direction: column;
    align-items: stretch;
  }
}

/* 赛事公告：标题是按钮，键盘也能打开；窄栏里长标题折行 */
.notice-item {
  display: flex;
  flex: 1;
  align-items: center;
  gap: 6px;
  min-width: 0;
  padding: 0;
  border: 0;
  background: none;
  color: inherit;
  font: inherit;
  text-align: left;
  cursor: pointer;
}

.notice-item:hover .notice-heading {
  color: var(--brand-text);
  text-decoration: underline;
}

.notice-heading {
  overflow-wrap: anywhere;
}

.notice-date {
  flex: none;
  font-variant-numeric: tabular-nums;
}
</style>
