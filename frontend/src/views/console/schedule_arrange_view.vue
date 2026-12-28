<script setup>
// 赛程编排（原型 admin_schedule.html，F-12、F-13、F-23）：待编排项目队列、编排表单、已编排赛程表。
// 编排时参赛名单由系统确定：预赛按报名编号取该项目还没排进预赛的已通过报名；决赛取预赛成绩靠前的运动员
// （项目没有预赛时取全部已通过的报名）。「本场人数」不填时由服务端决定。
// 同一场地、同一裁判的时间段不得相交，冲突时接口返回 409 并写明对方的赛程编号。
// 所选赛事记在地址栏的 event 参数里。
import { computed, onMounted, reactive, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'

import { exportSchedules } from '@/api/export'
import { eventApi } from '@/api/event'
import { scheduleApi } from '@/api/schedule'
import { userApi } from '@/api/user'
import Icon from '@/components/base_icon.vue'
import BasePagination from '@/components/base_pagination.vue'
import BaseTag from '@/components/base_tag.vue'
import ConfirmDialog from '@/components/confirm_dialog.vue'
import FormField from '@/components/form_field.vue'
import ResultStatusTag from '@/components/result_status_tag.vue'
import { toast } from '@/components/toast'
import { useAuthStore } from '@/stores/auth_store'
import { focusFirstInvalid, splitApiError } from '@/utils/form_errors'
import { datesBetween, formatClock, formatCount, formatDate } from '@/utils/format'
import { PERMISSION } from '@/utils/permissions'
import { PUBLISH_TAG, ROUND_OPTIONS } from '@/utils/status_labels'
import { useExport } from '@/utils/use_export'
import { rules, validateFields } from '@/utils/validators'

const PAGE_SIZE = 10
const DEFAULT_DURATION = 30
// 一场赛程最长一天
const MAX_DURATION = 24 * 60
const MAX_CAPACITY = 1000
const JUDGE_PAGE_SIZE = 100
// 表单里的字段；start_time 在表单里拆成 date 与 time 两项
const FIELDS = ['item_id', 'round', 'start_time', 'duration_minutes', 'capacity', 'venue', 'judge']

const route = useRoute()
const router = useRouter()
const auth = useAuthStore()
const canExport = computed(() => auth.hasPermission(PERMISSION.EXPORT_DATA))
const { exporting, runExport } = useExport()

// ---- 筛选：赛事与比赛日记在地址栏里 ----
const selectedEventId = computed(() => Number(route.query.event) || 0)
const dateFilter = computed({
  get: () => String(route.query.date || ''),
  set: (value) => updateQuery({ date: value || undefined }),
})

function updateQuery(patch) {
  return router.replace({ query: { ...route.query, ...patch } })
}

const eventChoice = computed({
  get: () => selectedEventId.value || '',
  // 换了赛事，比赛日的筛选随之作废
  set: (id) => updateQuery({ event: id || undefined, date: undefined }),
})

// ---- 赛事：列表与所选赛事的详情（带各项目的编排进度）----
const events = ref([])
const detail = ref(null)
const detailLoading = ref(false)
const detailError = ref('')
// 请求序号：快速切换赛事时只采用最后一次请求的结果
let detailRequest = 0

// 地址栏指定的赛事不在前 100 场里时，用它的详情补一个选项
const eventOptions = computed(() =>
  detail.value && !events.value.some((event) => event.id === detail.value.id)
    ? [detail.value, ...events.value]
    : events.value,
)
const dateOptions = computed(() => datesBetween(detail.value?.start_date, detail.value?.end_date))
const items = computed(() => detail.value?.items ?? [])

async function loadEvents() {
  try {
    const { data } = await eventApi.list({ page_size: 100 })
    events.value = data.results
  } catch (error) {
    // 赛事取不到时仍可按地址栏里的赛事编排
    events.value = []
    toast.error(`赛事列表加载失败：${error.message}`)
  }
}

/** 取所选赛事的详情。中途又换了赛事时，这次的结果作废 */
async function loadDetail() {
  const id = selectedEventId.value
  const request = ++detailRequest
  detail.value = null
  detailError.value = ''
  if (!id) return
  detailLoading.value = true
  try {
    const { data } = await eventApi.detail(id, { with_progress: 1 })
    if (request !== detailRequest) return
    detail.value = data
    // 还没选项目（或选的是别的赛事的项目）时，缺省选队列里第一项没编排完的
    if (!editing.value && !data.items.some((item) => item.id === Number(form.item_id))) {
      pickItem(data.items.find((item) => !isDone(item)) ?? data.items[0] ?? null)
    }
  } catch (error) {
    if (request !== detailRequest) return
    detailError.value = error.message
  } finally {
    if (request === detailRequest) detailLoading.value = false
  }
}

// ---- 待编排队列 ----

/** 编排完毕：决赛有了，并且预赛（如果有）已经把审核通过的报名排完 */
function isDone(item) {
  const progress = item?.progress
  return Boolean(progress?.final_arranged) &&
    (progress.prelim_heat_count === 0 || progress.prelim_pending_count === 0)
}

/** 队列里每个项目的进度说明 */
function progressText(item) {
  const progress = item.progress
  if (isDone(item)) return '已编排完毕'
  if (progress.final_arranged) return `决赛已编排，预赛还有 ${progress.prelim_pending_count} 人未排`
  if (progress.approved_count === 0) return '还没有审核通过的报名'
  if (progress.prelim_heat_count === 0) return `审核通过 ${progress.approved_count} 人 · 未编排`
  if (progress.prelim_pending_count > 0) {
    return `预赛 ${progress.prelim_heat_count} 组 · 还有 ${progress.prelim_pending_count} 人未排`
  }
  if (!progress.prelim_submitted) return `预赛 ${progress.prelim_heat_count} 组已排完 · 等预赛成绩提交`
  if (progress.final_candidate_count === 0) return '预赛没有有效成绩，编排不了决赛'
  return `预赛成绩已提交 · 决赛候选 ${progress.final_candidate_count} 人`
}

// 没编排完的排在前面，各组里沿用项目的新增顺序
const queue = computed(() => [...items.value].sort((a, b) => Number(isDone(a)) - Number(isDone(b))))
const pendingCount = computed(() => items.value.filter((item) => !isDone(item)).length)

// ---- 录入裁判的下拉：启用状态的裁判 ----
const judges = ref([])
const judgesError = ref('')

async function loadJudges() {
  try {
    // 用户列表每页上限 100，裁判人数不多，一次取完
    const { data } = await userApi.list({ role: 'judge', status: 1, page_size: JUDGE_PAGE_SIZE })
    judges.value = data.results
  } catch (error) {
    // 取不到裁判（如当前账号没有用户账号管理权限）时表单仍可填写，保存时会被拦下
    judges.value = []
    judgesError.value = error.message
  }
}

// ---- 编排表单 ----
const formRef = ref(null)
const form = reactive({
  item_id: '',
  round: '',
  date: '',
  time: '',
  duration_minutes: String(DEFAULT_DURATION),
  capacity: '',
  venue: '',
  judge: '',
})
const errors = reactive(
  Object.fromEntries(
    ['item_id', 'round', 'date', 'time', 'duration_minutes', 'capacity', 'venue', 'judge'].map(
      (field) => [field, ''],
    ),
  ),
)
// 表单上方的提示：接口返回的业务冲突（409）或对不上字段的校验信息（400）
const formErrors = ref([])
const saving = ref(false)
// 正在修改的赛程；null 表示在编排新的赛程
const editing = ref(null)

const pickedItem = computed(() => items.value.find((item) => item.id === Number(form.item_id)))

function resetErrors() {
  for (const field of Object.keys(errors)) errors[field] = ''
  formErrors.value = []
}

/** 把表单重置成「给 item 编排一场新的赛程」 */
function resetForm(item = null) {
  editing.value = null
  Object.assign(form, {
    item_id: item ? String(item.id) : '',
    round: item ? defaultRound(item) : '',
    date: item ? dateFilter.value || dateOptions.value[0] || '' : '',
    time: '',
    duration_minutes: String(DEFAULT_DURATION),
    capacity: '',
    venue: '',
    judge: '',
  })
  resetErrors()
}

/** 连续编排时保留日期、时间、时长、场地、裁判，只换项目、轮次与人数 */
function carryOver(item) {
  const kept = {
    date: form.date,
    time: form.time,
    duration_minutes: form.duration_minutes,
    venue: form.venue,
    judge: form.judge,
  }
  resetForm(item)
  Object.assign(form, kept)
}

/** 新选一个项目时轮次的缺省值：赛制里写了「预赛」的是预赛，其余是决赛；决赛编排不了时退回预赛 */
function defaultRound(item) {
  if (item?.format?.includes('预赛')) return '预赛'
  return finalBlocked(item) ? '预赛' : '决赛'
}

/** 现在不能编排决赛的原因；可以编排时返回空串 */
function finalBlocked(item) {
  const progress = item?.progress
  if (!progress) return ''
  if (progress.final_arranged) return '这个项目的决赛已经编排过'
  if (progress.prelim_heat_count > 0 && !progress.prelim_submitted) return '预赛成绩提交之后才能编排决赛'
  if (progress.final_candidate_count === 0) return '预赛成绩里没有有效成绩，没有可编排进决赛的运动员'
  return ''
}

function pickItem(item) {
  if (editing.value || item?.id !== Number(form.item_id)) resetForm(item)
}

/** 编排完一场后接着编排队列里的下一项：当前项目之后的第一项，排到末尾时回到队首 */
function pickNext() {
  const rest = queue.value.filter((item) => !isDone(item))
  const index = rest.findIndex((item) => item.id === Number(form.item_id))
  carryOver(rest[index + 1] ?? rest[0] ?? pickedItem.value)
}

/** 「本场人数」的说明：不填时服务端怎么取人 */
const capacityHint = computed(() => {
  const progress = pickedItem.value?.progress
  if (!progress) return '选了项目之后给出建议人数'
  if (form.round === '决赛') {
    if (progress.prelim_heat_count === 0) return `不填取全部审核通过的报名（${progress.approved_count} 人）`
    if (progress.prelim_submitted) return `不填取预赛成绩靠前的 8 人（候选 ${progress.final_candidate_count} 人）`
    return ''
  }
  if (form.round === '预赛') return `不填取全部还没排进预赛的报名（${progress.prelim_pending_count} 人）`
  return '预赛按报名编号依次取人，决赛取预赛成绩靠前的运动员'
})

const footNote = computed(() => {
  if (editing.value) return '已录入成绩的赛程不能修改；要改先由管理员在「成绩管理」里撤回成绩'
  const progress = pickedItem.value?.progress
  return progress ? `审核通过 ${progress.approved_count} 人` : '从左侧队列里选一个项目开始编排'
})

// 1 到 max 之间的整数
function integerRule(min, max, label) {
  return (value) => {
    const text = String(value ?? '').trim()
    if (!/^\d+$/.test(text)) return `${label}须是整数`
    if (Number(text) < min) return `${label}不能小于 ${min}`
    if (Number(text) > max) return `${label}不能超过 ${max}`
    return ''
  }
}

// 选填的正整数：留空表示由服务端决定
function optionalIntegerRule(max, label) {
  const rule = integerRule(1, max, label)
  return (value) => (String(value ?? '').trim() ? rule(value) : '')
}

const FIELD_RULES = {
  item_id: [rules.requiredChoice('比赛项目')],
  round: [rules.requiredChoice('轮次')],
  date: [rules.required('比赛日期')],
  time: [rules.required('开始时间')],
  duration_minutes: [integerRule(1, MAX_DURATION, '预计时长')],
  capacity: [optionalIntegerRule(MAX_CAPACITY, '本场人数')],
  venue: [rules.required('场地'), rules.maxLength(100, '场地')],
  judge: [rules.requiredChoice('录入裁判')],
}

async function submit({ next = false } = {}) {
  resetErrors()
  const values = {
    item_id: form.item_id,
    round: form.round,
    date: form.date,
    time: form.time,
    duration_minutes: form.duration_minutes,
    capacity: form.capacity,
    venue: form.venue.trim(),
    judge: form.judge,
  }
  const found = validateFields(values, FIELD_RULES)
  if (Object.keys(found).length) {
    Object.assign(errors, found)
    focusFirstInvalid(formRef)
    return
  }
  const target = editing.value
  // 接口要的是带时区的开始时间；服务器与用户都在北京时间
  const payload = {
    start_time: `${form.date}T${form.time}:00+08:00`,
    duration_minutes: Number(form.duration_minutes),
    venue: values.venue,
    judge: Number(form.judge),
  }
  saving.value = true
  try {
    if (target) {
      await scheduleApi.update(target.id, payload)
      toast.success('赛程已修改')
    } else {
      const { data } = await scheduleApi.create({
        item_id: Number(form.item_id),
        round: form.round,
        ...payload,
        // 本场人数留空时不传，由服务端决定
        ...(values.capacity ? { capacity: Number(values.capacity) } : {}),
      })
      toast.success(`已编排：${data.round_label}（${data.schedule_no}）`)
    }
    await Promise.all([loadDetail(), load()])
    if (target) {
      // 修改完回到编排新的赛程
      resetForm(pickedItem.value)
    } else if (next) {
      pickNext()
    } else {
      carryOver(pickedItem.value)
    }
  } catch (error) {
    // 400：字段校验（如比赛时间不在赛事的比赛日期之内）；409：时间冲突、没有可编排的运动员
    const split = splitApiError(error, FIELDS)
    Object.assign(errors, split.fieldErrors)
    // 开始时间在表单里拆成了日期与时间两项：对不上比赛的日期，提示放在日期下面
    errors.date = split.fieldErrors.start_time ?? ''
    formErrors.value = split.formErrors
    if (Object.keys(split.fieldErrors).length) focusFirstInvalid(formRef)
  } finally {
    saving.value = false
  }
}

/** 点表格里的「编辑」：把这场赛程的可改项带进表单 */
function startEdit(row) {
  resetErrors()
  editing.value = row
  Object.assign(form, {
    item_id: String(row.item_id),
    round: row.round,
    date: formatDate(row.start_time),
    time: formatClock(row.start_time),
    duration_minutes: String(row.duration_minutes),
    capacity: '',
    venue: row.venue,
    judge: row.judge ? String(row.judge) : '',
  })
  formRef.value?.scrollIntoView({ block: 'start' })
}

function cancelEdit() {
  resetForm(pickedItem.value)
}

/** 下拉里换了一个项目：只换项目与轮次，其余保留 */
function onItemChange() {
  const item = pickedItem.value
  if (!editing.value && item) form.round = defaultRound(item)
}

// ---- 已编排赛程 ----
const list = ref([])
const count = ref(0)
const page = ref(1)
const loading = ref(false)
const loadError = ref('')
// 请求序号：快速切换条件时只采用最后一次请求的结果
let listRequest = 0

async function load() {
  const request = ++listRequest
  if (!selectedEventId.value) return
  loading.value = true
  loadError.value = ''
  try {
    const params = {
      event_id: selectedEventId.value,
      scope: 'all',
      page: page.value,
      page_size: PAGE_SIZE,
    }
    if (dateFilter.value) params.date = dateFilter.value
    const { data } = await scheduleApi.list(params)
    // 期间又切换过：丢弃这次过期的响应
    if (request !== listRequest) return
    list.value = data.results
    count.value = data.count
  } catch (error) {
    if (request !== listRequest) return
    // 赛程变少后当前页可能已经不存在：回到第一页
    if (error.status === 404 && page.value > 1) {
      page.value = 1
      await load()
      return
    }
    list.value = []
    count.value = 0
    loadError.value = error.message
  } finally {
    if (request === listRequest) loading.value = false
  }
}

function changePage(next) {
  page.value = next
  load()
}

watch(dateFilter, () => {
  page.value = 1
  load()
})

// 已录入成绩的赛程不能修改、删除
const isEditable = (schedule) => schedule.result_status === '未录入'
const publishLabel = (schedule) => (schedule.published === 1 ? '已发布' : '未发布')

// ---- 发布、删除：先确认再执行 ----
const ACTION_TEXT = {
  publish: {
    title: '发布赛程',
    confirm: '发布',
    danger: false,
    message: (row) =>
      `发布后运动员、裁判与观众都能查到「${row.item_name} · ${row.round_label}」，发布后不能撤回。确定发布？`,
  },
  remove: {
    title: '删除赛程',
    confirm: '删除',
    danger: true,
    message: (row) =>
      `确定删除「${row.item_name} · ${row.round_label}」（${row.schedule_no}）？连同参赛名单一起删除，删除后不能恢复。`,
  },
}
// 要执行的操作：{kind, row}
const action = ref(null)
const actionLoading = ref(false)
const actionError = ref('')
const actionText = computed(() => ACTION_TEXT[action.value?.kind] ?? null)
const actionMessage = computed(() => (action.value ? actionText.value.message(action.value.row) : ''))

async function runAction() {
  const { kind, row } = action.value
  actionLoading.value = true
  actionError.value = ''
  try {
    if (kind === 'publish') {
      await scheduleApi.publish(row.id)
      toast.success('赛程已发布')
    } else {
      await scheduleApi.remove(row.id)
      toast.success('删除成功')
      // 正在修改的就是这一场时，表单回到编排新的赛程
      if (editing.value?.id === row.id) resetForm(pickedItem.value)
    }
    action.value = null
    await Promise.all([loadDetail(), load()])
  } catch (error) {
    // 网络错误的提示已由请求封装统一给出；409：已录入成绩的赛程不能删除
    if (!error.network) actionError.value = error.message
  } finally {
    actionLoading.value = false
  }
}

/** 导出生效的筛选条件下的赛程表（未发布的赛程也在内） */
function exportList() {
  if (!selectedEventId.value) return
  const params = { event_id: selectedEventId.value }
  if (dateFilter.value) params.date = dateFilter.value
  runExport(exportSchedules, params, '赛程表已导出')
}

watch(selectedEventId, () => {
  list.value = []
  count.value = 0
  page.value = 1
  loadDetail()
  load()
})

onMounted(() => {
  loadJudges()
  if (selectedEventId.value) {
    // 地址栏里指定了赛事：详情、赛程与赛事列表同时取
    loadDetail()
    load()
    loadEvents()
    return
  }
  // 没有指定时看第一场；选定后由监听去取详情与赛程
  loadEvents().then(() => {
    if (!selectedEventId.value && events.value.length) updateQuery({ event: events.value[0].id })
  })
})
</script>

<template>
  <div>
    <div class="page-head">
      <div>
        <h1>赛程编排</h1>
        <p>对审核通过的报名按项目编排比赛时间、场地与录入裁判；发布后各角色才能查询</p>
      </div>
      <div v-if="canExport" class="page-actions">
        <button type="button" class="btn" :disabled="exporting || !selectedEventId" @click="exportList">
          <Icon name="download" small />{{ exporting ? '导出中…' : '导出赛程' }}
        </button>
      </div>
    </div>

    <!-- 两个下拉都是立即生效；拦住表单提交，免得按回车刷新页面 -->
    <form class="filters" @submit.prevent>
      <div class="filter-item">
        <label for="filter-event">赛事</label>
        <select id="filter-event" v-model="eventChoice" class="select">
          <option v-if="!eventOptions.length" value="">暂无赛事</option>
          <option v-for="event in eventOptions" :key="event.id" :value="event.id">{{ event.name }}</option>
        </select>
      </div>
      <div class="filter-item">
        <label for="filter-date">日期</label>
        <select id="filter-date" v-model="dateFilter" class="select" :disabled="!dateOptions.length">
          <option value="">全部日期</option>
          <option v-for="day in dateOptions" :key="day" :value="day">{{ day }}</option>
        </select>
      </div>
    </form>

    <section v-if="detailLoading && !detail" class="card">
      <div class="state" role="status">
        <span class="spinner" aria-hidden="true"></span>加载中…
      </div>
    </section>
    <section v-else-if="detailError" class="card">
      <div class="state">
        <Icon name="refresh" />
        <div class="state-title">比赛项目加载失败</div>
        <p>{{ detailError }}</p>
        <button type="button" class="btn" @click="loadDetail">重试</button>
      </div>
    </section>
    <section v-else-if="!detail" class="card">
      <div class="state">
        <Icon name="calendar" />
        <div class="state-title">暂无赛事</div>
        <p>先在「赛事管理」里发布赛事并添加比赛项目，再回到这里编排赛程。</p>
      </div>
    </section>

    <template v-else>
      <div class="board">
        <section class="card board-queue">
          <div class="card-head">
            <div>
              <div class="card-title">待编排项目</div>
              <div class="card-sub">共 {{ items.length }} 项 · 待编排 {{ pendingCount }} 项</div>
            </div>
            <div></div>
          </div>
          <div v-if="!items.length" class="state">
            <Icon name="clipboard" />
            <div class="state-title">这场比赛还没有比赛项目</div>
            <p>先在「赛事管理」里给赛事添加比赛项目。</p>
          </div>
          <div v-else class="queue">
            <button
              v-for="item in queue"
              :key="item.id"
              type="button"
              class="queue-item"
              :class="{ on: item.id === Number(form.item_id) && !editing, done: isDone(item) }"
              @click="pickItem(item)"
            >
              <span class="queue-name">
                <Icon :name="isDone(item) ? 'check' : 'timer'" small />{{ item.name }}（{{ item.group_name }}）
              </span>
              <span class="small muted queue-note">{{ progressText(item) }}</span>
            </button>
          </div>
        </section>

        <section class="card">
          <div class="card-head">
            <div>
              <div class="card-title">
                {{ editing ? `修改赛程 · ${editing.schedule_no}` : '编排赛程' }}
              </div>
              <div class="card-sub">保存后进入下方「已编排赛程」，发布后运动员、裁判与观众才能查询</div>
            </div>
            <div></div>
          </div>
          <form ref="formRef" class="card-body" novalidate @submit.prevent="submit()">
            <div v-if="formErrors.length" class="form-alert" role="alert">
              <ul><li v-for="message in formErrors" :key="message">{{ message }}</li></ul>
            </div>

            <div class="form-grid">
              <FormField label="比赛项目" required :error="errors.item_id">
                <template #default="{ control }">
                  <select
                    v-bind="control"
                    v-model="form.item_id"
                    class="select"
                    :disabled="Boolean(editing)"
                    @change="onItemChange"
                  >
                    <option value="" disabled>请选择比赛项目</option>
                    <option v-for="item in items" :key="item.id" :value="String(item.id)">{{ item.name }}</option>
                  </select>
                </template>
              </FormField>

              <FormField label="组别" hint="组别随比赛项目确定">
                <template #default>
                  <input class="input" :value="pickedItem?.group_name || ''" readonly />
                </template>
              </FormField>

              <FormField
                label="轮次"
                required
                :error="errors.round"
                :hint="form.round === '决赛' ? '' : finalBlocked(pickedItem)"
              >
                <template #default="{ control }">
                  <select v-bind="control" v-model="form.round" class="select" :disabled="Boolean(editing)">
                    <option value="" disabled>请选择轮次</option>
                    <option
                      v-for="option in ROUND_OPTIONS"
                      :key="option"
                      :value="option"
                      :disabled="option === '决赛' && Boolean(finalBlocked(pickedItem))"
                    >{{ option }}</option>
                  </select>
                </template>
              </FormField>

              <FormField label="赛程编号">
                <template #default>
                  <input class="input" :value="editing?.schedule_no || ''" readonly placeholder="保存后自动生成" />
                </template>
              </FormField>

              <FormField label="比赛日期" required :error="errors.date">
                <template #default="{ control }">
                  <input
                    v-bind="control"
                    v-model="form.date"
                    class="input"
                    type="date"
                    :min="detail.start_date"
                    :max="detail.end_date"
                  />
                </template>
              </FormField>

              <FormField label="开始时间" required :error="errors.time">
                <template #default="{ control }">
                  <input v-bind="control" v-model="form.time" class="input" type="time" step="60" />
                </template>
              </FormField>

              <FormField
                label="预计时长（分钟）"
                required
                :error="errors.duration_minutes"
                hint="用于判断比赛何时结束，以及同一场地、同一裁判的时间是否冲突"
              >
                <template #default="{ control }">
                  <input
                    v-bind="control"
                    v-model="form.duration_minutes"
                    class="input"
                    type="number"
                    :min="1"
                    :max="MAX_DURATION"
                    step="1"
                  />
                </template>
              </FormField>

              <FormField label="本场人数" :error="errors.capacity" :hint="capacityHint">
                <template #default="{ control }">
                  <input
                    v-bind="control"
                    v-model="form.capacity"
                    class="input"
                    type="number"
                    min="1"
                    :max="MAX_CAPACITY"
                    step="1"
                    placeholder="不填由系统决定"
                    :disabled="Boolean(editing)"
                  />
                </template>
              </FormField>

              <FormField label="场地" required :error="errors.venue">
                <template #default="{ control }">
                  <input
                    v-bind="control"
                    v-model="form.venue"
                    class="input"
                    type="text"
                    maxlength="100"
                    placeholder="如：径赛跑道、田赛区"
                  />
                </template>
              </FormField>

              <FormField
                label="录入裁判"
                required
                :error="errors.judge"
                :hint="judgesError ? `裁判列表加载失败：${judgesError}` : '比赛结束后由这名裁判录入成绩'"
              >
                <template #default="{ control }">
                  <select v-bind="control" v-model="form.judge" class="select">
                    <option value="" disabled>请选择录入裁判</option>
                    <option v-for="judge in judges" :key="judge.id" :value="String(judge.id)">
                      {{ judge.real_name }}（{{ judge.username }}）
                    </option>
                  </select>
                </template>
              </FormField>
            </div>

            <div class="between mt16">
              <span class="small muted">{{ footNote }}</span>
              <span class="row">
                <button type="button" class="btn" :disabled="saving" @click="cancelEdit">取消</button>
                <button v-if="editing" type="submit" class="btn btn-primary" :disabled="saving">
                  {{ saving ? '保存中…' : '保存修改' }}
                </button>
                <template v-else>
                  <button type="submit" class="btn" :disabled="saving">{{ saving ? '保存中…' : '保存' }}</button>
                  <button
                    type="button"
                    class="btn btn-primary"
                    :disabled="saving"
                    @click="submit({ next: true })"
                  >
                    <Icon name="check" small />保存并编排下一项
                  </button>
                </template>
              </span>
            </div>
          </form>
        </section>
      </div>

      <section class="card mt16">
        <div class="card-head">
          <div>
            <div class="card-title">已编排赛程</div>
            <div class="card-sub">未发布的赛程只有管理员能看到</div>
          </div>
          <span v-if="loading" class="row small muted" role="status">
            <span class="spinner spinner-sm" aria-hidden="true"></span>加载中…
          </span>
          <div v-else></div>
        </div>

        <div v-if="loading && !list.length" class="state" role="status">
          <span class="spinner" aria-hidden="true"></span>加载中…
        </div>
        <div v-else-if="loadError" class="state">
          <Icon name="refresh" />
          <div class="state-title">赛程加载失败</div>
          <p>{{ loadError }}</p>
          <button type="button" class="btn" @click="load">重试</button>
        </div>
        <div v-else-if="!list.length" class="state">
          <Icon name="calendar" />
          <div class="state-title">{{ dateFilter ? '这个比赛日还没有编排赛程' : '还没有编排赛程' }}</div>
          <p>用上方的表单编排第一场赛程。</p>
        </div>
        <div v-else class="table-wrap" :aria-busy="loading">
          <table class="tbl">
            <thead>
              <tr>
                <th scope="col">赛程编号</th>
                <th scope="col">比赛时间</th>
                <th scope="col">比赛</th>
                <th scope="col">场地</th>
                <th scope="col">录入裁判</th>
                <th scope="col">发布</th>
                <th scope="col">成绩</th>
                <th scope="col">操作</th>
              </tr>
            </thead>
            <tbody>
              <tr v-for="row in list" :key="row.id" :class="{ top: row.id === editing?.id }">
                <td>{{ row.schedule_no }}</td>
                <td class="num">
                  {{ formatDate(row.start_time) }} {{ formatClock(row.start_time) }}–{{ formatClock(row.end_time) }}
                </td>
                <td>
                  <span class="strong">{{ row.item_name }}</span><br>
                  <span class="small muted">{{ row.group_name }} · {{ row.round_label }}</span>
                </td>
                <td>{{ row.venue }}</td>
                <td>{{ row.judge_name || '—' }}</td>
                <td>
                  <BaseTag
                    :label="publishLabel(row)"
                    :variant="PUBLISH_TAG[publishLabel(row)] ?? ''"
                  />
                </td>
                <td><ResultStatusTag :status="row.result_status" /></td>
                <td>
                  <span class="ops">
                    <button
                      v-if="row.published !== 1"
                      type="button"
                      class="btn btn-link btn-sm"
                      @click="action = { kind: 'publish', row }"
                    >发布</button>
                    <!-- 已录入成绩的赛程不能修改、删除 -->
                    <template v-if="isEditable(row)">
                      <button type="button" class="btn btn-link btn-sm" @click="startEdit(row)">编辑</button>
                      <button
                        type="button"
                        class="btn btn-link btn-sm danger"
                        @click="action = { kind: 'remove', row }"
                      >删除</button>
                    </template>
                  </span>
                </td>
              </tr>
            </tbody>
          </table>
        </div>

        <div v-if="!loading && !loadError" class="pager">
          <span>共 {{ formatCount(count) }} 场</span>
          <BasePagination :page="page" :page-size="PAGE_SIZE" :total="count" @change="changePage" />
        </div>
      </section>
    </template>

    <ConfirmDialog
      :open="Boolean(action)"
      :title="actionText?.title || '请确认'"
      :message="actionMessage"
      :confirm-text="actionText?.confirm || '确定'"
      :danger="Boolean(actionText?.danger)"
      :loading="actionLoading"
      :error="actionError"
      @confirm="runAction"
      @cancel="action = null"
    />
  </div>
</template>

<style scoped>
/* 待编排队列：原型 shell.css 的 .queue a 是链接，这里整行是可以点的按钮，布局与配色沿用原型。
   进度说明比原型的「已通过 N 人」长，放不下时整段换到下一行，不要从词中间折断 */
.queue-item {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  justify-content: space-between;
  gap: 2px 12px;
  width: 100%;
  padding: 11px 18px;
  border: 0;
  border-bottom: 1px solid var(--border);
  background: none;
  color: inherit;
  font: inherit;
  font-size: 13px;
  text-align: left;
  cursor: pointer;
}
.queue-item:last-child {
  border-bottom: 0;
}
.queue-item:hover {
  background: var(--surface-2);
}
.queue-item.on {
  background: var(--brand-soft);
  box-shadow: inset 3px 0 0 var(--brand);
}
.queue-name {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  min-width: 0;
}
.queue-note {
  white-space: nowrap;
}
</style>
