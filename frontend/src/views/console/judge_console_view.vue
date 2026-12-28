<script setup>
// 裁判工作台（原型 judge_console.html，F-14、F-15）：某一天的执裁概况与本人的执裁赛程，待录入的赛程直接进入录入。
// 赛程由管理员编排并发布后才出现在这里；比赛状态由服务端按时间推算，这里不用浏览器的时间另算。
// 看哪一天记在地址栏的 date 参数里，缺省是今天（从成绩录入页返回时还是这一天）。
import { computed, onMounted, ref, watch } from 'vue'
import { RouterLink, useRoute, useRouter } from 'vue-router'

import { scheduleApi } from '@/api/schedule'
import BaseTag from '@/components/base_tag.vue'
import Icon from '@/components/base_icon.vue'
import JudgeFinishDialog from '@/components/judge_finish_dialog.vue'
import { useAuthStore } from '@/stores/auth_store'
import { fetchAll } from '@/utils/fetch_all'
import { formatClock, formatCount, formatLocalDate } from '@/utils/format'
import { PERMISSION } from '@/utils/permissions'

const WEEKDAYS = ['周日', '周一', '周二', '周三', '周四', '周五', '周六']

const route = useRoute()
const router = useRouter()
const auth = useAuthStore()
const user = computed(() => auth.user)

// 「执裁赛程」需要成绩录入权限：角色的权限被收回时不发请求，直接说明原因
const canEnter = computed(() => auth.hasPermission(PERMISSION.RESULT_ENTER))
const today = formatLocalDate()

const date = computed({
  get: () => String(route.query.date || today),
  set: (value) => router.replace({ query: { ...route.query, date: value || undefined } }),
})
const isToday = computed(() => date.value === today)
const dateLabel = computed(() => {
  const [year, month, day] = date.value.split('-').map(Number)
  return `${date.value} ${WEEKDAYS[new Date(year, month - 1, day).getDay()]}`
})

const schedules = ref([])
const loading = ref(false)
const loadError = ref('')
// 要提前结束的赛程
const finishTarget = ref(null)
// 请求序号：快速切换日期时只采用最后一次请求的结果
let listRequest = 0

async function load() {
  const request = ++listRequest
  loading.value = true
  loadError.value = ''
  try {
    const rows = await fetchAll((params) => scheduleApi.judged({ ...params, date: date.value }))
    // 期间又切换过：丢弃这次过期的响应
    if (request !== listRequest) return
    schedules.value = rows
  } catch (error) {
    if (request !== listRequest) return
    schedules.value = []
    loadError.value = error.message
  } finally {
    if (request === listRequest) loading.value = false
  }
}

watch(date, () => {
  schedules.value = []
  load()
})

/** 执裁赛程此刻的状态：比赛状态与成绩状态合在一起说 */
function stateOf(schedule) {
  if (schedule.status === '进行中') return { text: '进行中', variant: 'brand' }
  if (schedule.status === '未开始') return { text: '未开始', variant: '' }
  const result = schedule.result_status
  if (result === '已发布') return { text: '已录入 · 已发布', variant: 'good' }
  if (result === '待发布') return { text: '已录入 · 待发布', variant: 'brand' }
  if (result === '录入中') return { text: '已结束 · 录入中', variant: 'warn' }
  if (result === '已撤回') return { text: '已撤回 · 待重新录入', variant: 'crit' }
  return { text: '已结束 · 待录入', variant: 'warn' }
}

// 比赛还没结束的可以提前结束；结束之后才能录入
const isOpen = (schedule) => schedule.status !== '已结束'
// 待录入：还没有提交过有效成绩（或成绩被撤回），需要录入
const isPending = (schedule) =>
  schedule.status === '已结束' && ['未录入', '录入中', '已撤回'].includes(schedule.result_status)

// ---- 概况 ----
// 已录入：成绩已提交给管理员（待发布或已发布）
const isEntered = (schedule) =>
  schedule.status === '已结束' && ['待发布', '已发布'].includes(schedule.result_status)
const enteredCount = computed(() => schedules.value.filter(isEntered).length)
const pendingCount = computed(() => schedules.value.filter(isPending).length)
const openCount = computed(() => schedules.value.filter(isOpen).length)
// 接口按开始时间排列：第一场进行中的就是当前这场，第一场未开始的就是最近的一场
const live = computed(() => schedules.value.find((schedule) => schedule.status === '进行中') ?? null)
const nextUp = computed(() => schedules.value.find((schedule) => schedule.status === '未开始') ?? null)

function entryTo(schedule) {
  return { name: 'score-entry', params: { id: schedule.id }, query: { date: date.value } }
}

/** 结束比赛之后用接口返回的赛程替换列表里的那一场 */
function onFinished(schedule) {
  finishTarget.value = null
  schedules.value = schedules.value.map((row) => (row.id === schedule.id ? schedule : row))
}

onMounted(() => {
  if (canEnter.value) load()
})
</script>

<template>
  <div>
    <div class="page-head">
      <div>
        <h1>裁判工作台</h1>
        <p>{{ user?.real_name }} · {{ user?.role_name }} · {{ dateLabel }}</p>
      </div>
      <div class="page-actions"></div>
    </div>

    <div v-if="!canEnter" class="alert">
      <Icon name="timer" small />
      <span>当前账号没有「成绩录入」权限，看不到执裁赛程。需要时请联系管理员在「角色权限设置」里开通。</span>
    </div>

    <template v-else>
      <div v-if="live" class="alert">
        <Icon name="play" small />
        <span>
          <b>当前进行</b>　{{ live.item_name }} · {{ live.group_name }} · {{ live.round_label }} ·
          {{ formatClock(live.start_time) }} · {{ live.venue }}
        </span>
      </div>

      <div class="kpi-row">
        <div class="stat">
          <div class="stat-label">{{ isToday ? '今日执裁' : '当日执裁' }}</div>
          <div class="stat-value">{{ formatCount(schedules.length) }} 场</div>
          <div class="stat-delta">{{ isToday ? '按比赛时间排列' : dateLabel }}</div>
        </div>
        <div class="stat">
          <div class="stat-label">已录入</div>
          <div class="stat-value">{{ formatCount(enteredCount) }} 场</div>
          <div class="stat-delta">成绩已提交给管理员</div>
        </div>
        <div class="stat">
          <div class="stat-label">待录入</div>
          <div class="stat-value">{{ formatCount(pendingCount) }} 场</div>
          <div class="stat-delta">比赛已结束</div>
        </div>
        <div class="stat">
          <div class="stat-label">进行中与未开始</div>
          <div class="stat-value">{{ formatCount(openCount) }} 场</div>
          <div class="stat-delta">
            <template v-if="nextUp">最近一场 {{ formatClock(nextUp.start_time) }}</template>
            <template v-else>{{ isToday ? '今天' : '这一天' }}没有别的比赛了</template>
          </div>
        </div>
      </div>

      <section class="card">
        <div class="card-head">
          <div>
            <div class="card-title">我的执裁赛程</div>
            <div class="card-sub">{{ dateLabel }} · 按比赛时间排序</div>
          </div>
          <div class="row">
            <span v-if="loading" class="row small muted" role="status">
              <span class="spinner spinner-sm" aria-hidden="true"></span>加载中…
            </span>
            <input v-model="date" type="date" class="input date-input" aria-label="按比赛日查看执裁赛程" />
          </div>
        </div>

        <div v-if="loading && !schedules.length" class="state" role="status">
          <span class="spinner" aria-hidden="true"></span>加载中…
        </div>
        <div v-else-if="loadError" class="state">
          <Icon name="refresh" />
          <div class="state-title">执裁赛程加载失败</div>
          <p>{{ loadError }}</p>
          <button type="button" class="btn" @click="load">重试</button>
        </div>
        <div v-else-if="!schedules.length" class="state">
          <Icon name="timer" />
          <div class="state-title">{{ isToday ? '今天没有执裁安排' : '这一天没有执裁安排' }}</div>
          <p>管理员编排并发布赛程后，指派给你的比赛会显示在这里。</p>
        </div>
        <div v-else class="table-wrap" :aria-busy="loading">
          <table class="tbl">
            <thead>
              <tr>
                <th scope="col">时间</th>
                <th scope="col">项目</th>
                <th scope="col">组别 · 轮次</th>
                <th scope="col">场地</th>
                <th scope="col">状态</th>
                <th scope="col">操作</th>
              </tr>
            </thead>
            <tbody>
              <tr v-for="schedule in schedules" :key="schedule.id">
                <td class="num">
                  {{ formatClock(schedule.start_time) }}–{{ formatClock(schedule.end_time) }}
                </td>
                <td>{{ schedule.item_name }}</td>
                <td>{{ schedule.group_name }} · {{ schedule.round_label }}</td>
                <td>{{ schedule.venue }}</td>
                <td>
                  <BaseTag :label="stateOf(schedule).text" :variant="stateOf(schedule).variant" />
                </td>
                <td>
                  <span class="ops">
                    <!-- 比赛还没结束的可以提前结束；结束之后才能录入成绩 -->
                    <button
                      v-if="isOpen(schedule)"
                      type="button"
                      class="btn btn-link btn-sm"
                      @click="finishTarget = schedule"
                    >结束比赛</button>
                    <!-- 待发布的可以再次提交更正；已发布的只能查看 -->
                    <RouterLink
                      v-else-if="isPending(schedule)"
                      class="btn btn-primary btn-sm"
                      :to="entryTo(schedule)"
                    >录入成绩</RouterLink>
                    <RouterLink
                      v-else-if="schedule.result_status === '待发布'"
                      class="btn btn-link btn-sm"
                      :to="entryTo(schedule)"
                    >修改成绩</RouterLink>
                    <RouterLink v-else class="btn btn-sm" :to="entryTo(schedule)">查看</RouterLink>
                  </span>
                </td>
              </tr>
            </tbody>
          </table>
        </div>
      </section>
    </template>

    <JudgeFinishDialog
      :open="Boolean(finishTarget)"
      :schedule="finishTarget"
      @close="finishTarget = null"
      @done="onFinished"
    />
  </div>
</template>

<style scoped>
/* 原型样式表里没有的结构样式：只用已有的令牌，不新增颜色值 */
.date-input {
  width: 150px;
  flex: none;
}
</style>
