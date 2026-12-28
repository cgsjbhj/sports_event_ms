<script setup>
// 我的赛程（原型 my_schedule.html，F-14）：按比赛日展示本人参加的、已发布的赛程，下方是全部赛程表。
// 本人名下的赛程很少（每个赛事最多报 2 个项目，预赛、决赛各一场），一次取完后在页面里按赛事、状态筛选。
// 所选赛事记在地址栏的 event 参数里。比赛状态由服务端按时间推算，这里不用浏览器的时间另算。
import { computed, onMounted, ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'

import { eventApi } from '@/api/event'
import { scheduleApi } from '@/api/schedule'
import Icon from '@/components/base_icon.vue'
import ScheduleStatusTag from '@/components/schedule_status_tag.vue'
import { fetchAll } from '@/utils/fetch_all'
import { formatClock, formatDate } from '@/utils/format'
import { SCHEDULE_STATUS_OPTIONS } from '@/utils/status_labels'

const WEEKDAYS = ['周日', '周一', '周二', '周三', '周四', '周五', '周六']
const ALL_DAY = 86_400_000

const route = useRoute()
const router = useRouter()

// 状态筛选；空串为全部状态
const status = ref('')
// 本人的全部已发布赛程，接口已按开始时间、组别排好
const schedules = ref([])
// 赛事列表里的前 100 场：用来取赛事的比赛日期，以及地址栏指定的赛事的名称
const events = ref([])
const loading = ref(false)
const loadError = ref('')

const selectedId = computed(() => Number(route.query.event) || 0)
// 地址栏指定的赛事既不在前 100 场里、本人也没有它的赛程时，取它的详情补上名称
const presetEvent = ref({ id: 0, name: '', start_date: null })

/** 赛事下拉只列本人有赛程的赛事；地址栏指定的赛事里没有本人的赛程时也列出来，让下拉框有选中项 */
const eventOptions = computed(() => {
  const listed = new Map(events.value.map((event) => [event.id, event]))
  const options = []
  for (const schedule of schedules.value) {
    if (options.some((option) => option.id === schedule.event_id)) continue
    const event = listed.get(schedule.event_id)
    options.push({
      id: schedule.event_id,
      name: schedule.event_name,
      start_date: event?.start_date ?? null,
    })
  }
  if (selectedId.value && !options.some((option) => option.id === selectedId.value)) {
    options.unshift(listed.get(selectedId.value) ?? presetEvent.value)
  }
  return options
})
const selectedEvent = computed(() => eventOptions.value.find((event) => event.id === selectedId.value))

const eventChoice = computed({
  get: () => (selectedId.value ? String(selectedId.value) : ''),
  set: (value) => selectEvent(Number(value)),
})

function selectEvent(id) {
  return router.replace({ query: { ...route.query, event: id ? String(id) : undefined } })
}

const filtered = computed(() =>
  schedules.value.filter(
    (schedule) =>
      schedule.event_id === selectedId.value && (!status.value || schedule.status === status.value),
  ),
)

/** 按比赛日分组，日期升序；同一天里沿用接口给的先后（开始时间、组别） */
const days = computed(() => {
  const groups = new Map()
  for (const schedule of filtered.value) {
    const date = formatDate(schedule.start_time)
    if (!groups.has(date)) groups.set(date, { date, schedules: [] })
    groups.get(date).schedules.push(schedule)
  }
  return [...groups.values()]
    .sort((a, b) => a.date.localeCompare(b.date))
    .map((group, index) => ({
      ...group,
      title: dayTitle(group.date),
      label: `第 ${dayIndex(group.date, index)} 比赛日`,
    }))
})

/** 「11 月 14 日 周六」 */
function dayTitle(date) {
  const [year, month, day] = date.split('-').map(Number)
  return `${month} 月 ${day} 日 ${WEEKDAYS[new Date(year, month - 1, day).getDay()]}`
}

/** 从赛事开赛日数起的第几个比赛日；取不到赛事的比赛日期时按分组的先后计 */
function dayIndex(date, fallback) {
  const start = selectedEvent.value?.start_date
  if (!start) return fallback + 1
  const [year, month, day] = date.split('-').map(Number)
  const [startYear, startMonth, startDay] = start.split('-').map(Number)
  const from = new Date(startYear, startMonth - 1, startDay).getTime()
  return Math.round((new Date(year, month - 1, day).getTime() - from) / ALL_DAY) + 1
}

const hasFilter = computed(() => Boolean(status.value))

async function load() {
  loading.value = true
  loadError.value = ''
  try {
    const rows = await fetchAll((params) => scheduleApi.mine(params))
    schedules.value = rows
    // 赛事列表取不到时页面照常可用，只是说不出「第几个比赛日」
    events.value = (await eventApi.list({ page_size: 100 }).catch(() => null))?.data.results ?? []
    const wanted = selectedId.value
    if (!wanted) {
      // 缺省看最近还有比赛的赛事（进行中、未开始的优先），都没有时看第一场
      const upcoming = rows.find((schedule) => schedule.status !== '已结束')
      await selectEvent((upcoming ?? rows[0])?.event_id || 0)
    } else if (
      !rows.some((schedule) => schedule.event_id === wanted) &&
      !events.value.some((event) => event.id === wanted)
    ) {
      // 地址栏指定的赛事不在前 100 场里：取它的详情补上名称与比赛日期
      try {
        const { data } = await eventApi.detail(wanted)
        presetEvent.value = { id: data.id, name: data.name, start_date: data.start_date }
      } catch {
        presetEvent.value = { id: wanted, name: `赛事 #${wanted}`, start_date: null }
      }
    }
  } catch (error) {
    schedules.value = []
    loadError.value = error.message
  } finally {
    loading.value = false
  }
}

onMounted(load)
</script>

<template>
  <div>
    <div class="page-head">
      <div>
        <h1>我的赛程</h1>
        <p>管理员发布后，这里显示你参加的比赛的时间与场地</p>
      </div>
      <div class="page-actions"></div>
    </div>

    <!-- 两个下拉都是立即生效，没有「查询」按钮；拦住表单提交，免得按回车刷新页面 -->
    <form class="filters" @submit.prevent>
      <div class="filter-item">
        <label for="filter-event">赛事</label>
        <select id="filter-event" v-model="eventChoice" class="select">
          <option v-if="!eventOptions.length" value="">暂无赛事</option>
          <option v-for="event in eventOptions" :key="event.id" :value="String(event.id)">
            {{ event.name }}
          </option>
        </select>
      </div>
      <div class="filter-item">
        <label for="filter-status">状态</label>
        <select id="filter-status" v-model="status" class="select">
          <option value="">全部</option>
          <option v-for="option in SCHEDULE_STATUS_OPTIONS" :key="option" :value="option">{{ option }}</option>
        </select>
      </div>
    </form>

    <section v-if="loading" class="card" role="status">
      <div class="state"><span class="spinner" aria-hidden="true"></span>加载中…</div>
    </section>
    <section v-else-if="loadError" class="card">
      <div class="state">
        <Icon name="refresh" />
        <div class="state-title">赛程加载失败</div>
        <p>{{ loadError }}</p>
        <button type="button" class="btn" @click="load">重试</button>
      </div>
    </section>
    <section v-else-if="!schedules.length" class="card">
      <div class="state">
        <Icon name="calendar" />
        <div class="state-title">暂无赛程</div>
        <p>管理员编排并发布赛程后，你参加的比赛会显示在这里。</p>
      </div>
    </section>
    <section v-else-if="!filtered.length" class="card">
      <div class="state">
        <Icon name="calendar" />
        <div class="state-title">
          {{ hasFilter ? `这场赛事里没有「${status}」的赛程` : '这场赛事里没有你参加的赛程' }}
        </div>
        <p v-if="hasFilter">换个状态看看，或清除筛选。</p>
        <button v-if="hasFilter" type="button" class="btn" @click="status = ''">清除筛选</button>
      </div>
    </section>

    <template v-else>
      <div class="grid">
        <section v-for="day in days" :key="day.date" class="card" :class="days.length === 1 ? 'col-12' : 'col-6'">
          <div class="card-head">
            <div>
              <div class="card-title">{{ day.title }}</div>
              <div class="card-sub">{{ day.label }} · 本人 {{ day.schedules.length }} 场</div>
            </div>
            <div></div>
          </div>
          <div class="card-body">
            <ul class="tl">
              <li
                v-for="schedule in day.schedules"
                :key="schedule.id"
                :class="{ on: schedule.status === '进行中' }"
              >
                <time>{{ formatClock(schedule.start_time) }}</time>　<b>{{ schedule.item_name }}</b><br>
                <span class="small muted">
                  {{ schedule.group_name }} · {{ schedule.round_label }} · {{ schedule.venue }}
                </span>
                <br>
                <ScheduleStatusTag :status="schedule.status" />
              </li>
            </ul>
          </div>
        </section>
      </div>

      <section class="card mt16">
        <div class="card-head">
          <div>
            <div class="card-title">全部赛程</div>
            <div class="card-sub">{{ selectedEvent?.name }} 中本人参加的比赛</div>
          </div>
          <div></div>
        </div>
        <div class="table-wrap">
          <table class="tbl">
            <thead>
              <tr>
                <th scope="col">日期</th>
                <th scope="col">时间</th>
                <th scope="col">项目</th>
                <th scope="col">组别</th>
                <th scope="col">轮次</th>
                <th scope="col">场地</th>
                <th scope="col">状态</th>
              </tr>
            </thead>
            <tbody>
              <tr v-for="schedule in filtered" :key="schedule.id">
                <td>{{ formatDate(schedule.start_time) }}</td>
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
      </section>
    </template>
  </div>
</template>
