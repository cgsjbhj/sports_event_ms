<script setup>
// 在线报名（原型 registration.html）：选赛事、勾选项目、填写报名信息、提交审核；下方是本人的报名记录。
// 姓名、学号、联系电话取自账号资料，只读；「学院 / 单位」可以改，记在报名记录上，不回写账号。
// 所选赛事记在地址栏的 event 参数里。能不能报、能报几个以服务端为准，这里按接口给的数据做前置限制。
import { computed, onMounted, reactive, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'

import { eventApi } from '@/api/event'
import { registrationApi } from '@/api/registration'
import Icon from '@/components/base_icon.vue'
import BasePagination from '@/components/base_pagination.vue'
import BaseTag from '@/components/base_tag.vue'
import FormField from '@/components/form_field.vue'
import { toast } from '@/components/toast'
import { useAuthStore } from '@/stores/auth_store'
import { focusFirstInvalid, splitApiError } from '@/utils/form_errors'
import { formatCount, formatDateTime, formatRegistrationTime } from '@/utils/format'
import { rules, validateFields } from '@/utils/validators'

const PAGE_SIZE = 10
const STEPS = ['选择赛事', '选择项目', '填写信息', '提交审核']
// 报名状态的标签配色（原型：待审核黄、已通过绿、已驳回红）
const STATUS_TAG = { 待审核: 'warn', 已通过: 'good', 已驳回: 'crit' }
const MISSING = '未填写'
const MISSING_HINT = '账号资料里没有填写，请联系管理员补充'
const UNIT_LABEL = '学院 / 单位'

const route = useRoute()
const router = useRouter()
const auth = useAuthStore()
const user = computed(() => auth.user || {})

const formRef = ref(null)
const form = reactive({ unit: '' })
const errors = reactive({ unit: '' })
// 表单上方的提示：接口返回的业务冲突（409）或对不上字段的校验信息（400）
const formErrors = ref([])
const submitting = ref(false)

const events = ref([])
const eventsError = ref('')
// 勾选的比赛项目编号，按勾选的先后排列
const selected = ref([])

const detail = ref(null)
const detailLoading = ref(false)
const detailError = ref('')

// 本人的全部报名：用来判断当前赛事下哪些项目已报过、哪些被驳回
const records = ref([])
// 「我的报名记录」表格当前页
const mine = ref([])
const mineCount = ref(0)
const minePage = ref(1)
const mineLoading = ref(false)
const mineError = ref('')

const selectedId = computed(() => Number(route.query.event) || 0)
const items = computed(() => detail.value?.items ?? [])
const isOpen = computed(() => Boolean(detail.value?.registration_open))
// 同一赛事每人最多可报的项目数，由接口给出
const entryLimit = computed(() => detail.value?.entry_limit ?? 0)

// 当前赛事下已占名额的报名：待审核与已通过
const activeHere = computed(
  () =>
    records.value.filter(
      (record) => record.event_id === selectedId.value && record.status !== '已驳回',
    ),
)
const activeItemIds = computed(() => new Set(activeHere.value.map((record) => record.item_id)))
// 被驳回的报名：记下最近一次的审核意见，提示可以重新报名（记录按提交时间倒序）
const rejectedRemarks = computed(() => {
  const remarks = {}
  for (const record of records.value) {
    if (record.event_id !== selectedId.value || record.status !== '已驳回') continue
    if (!(record.item_id in remarks)) {
      remarks[record.item_id] = record.review_remark || '未填写审核意见'
    }
  }
  return remarks
})
const remaining = computed(() => Math.max(0, entryLimit.value - activeHere.value.length))
/** 上次被驳回的提示：只在本人现在没有这个项目的有效报名时显示，免得与「已报名」并列 */
const rejectedHint = computed(() => {
  const hints = {}
  for (const [itemId, remark] of Object.entries(rejectedRemarks.value)) {
    if (!activeItemIds.value.has(Number(itemId))) hints[itemId] = remark
  }
  return hints
})
const chosenItems = computed(() => items.value.filter((item) => selected.value.includes(item.id)))
const chosenNames = computed(() => chosenItems.value.map((item) => item.name).join('、'))

// 下拉框的选项：地址栏指定的赛事不在列表的前 100 场里时，把它的详情补进去，保证下拉框有选中项
const eventOptions = computed(() => {
  const listed = events.value.some((event) => event.id === detail.value?.id)
  return detail.value && !listed ? [detail.value, ...events.value] : events.value
})
const selectionListed = computed(() =>
  eventOptions.value.some((event) => event.id === selectedId.value),
)
const eventChoice = computed({
  get: () => (selectedId.value ? String(selectedId.value) : ''),
  set: (value) => selectEvent(Number(value) || 0),
})

// 步骤条的进度：选了赛事 → 勾了项目 → 填了单位 → 可以提交
const currentStep = computed(() => {
  if (!detail.value) return 1
  if (!chosenItems.value.length) return 2
  return form.unit.trim() ? 4 : 3
})

// 请求序号：快速切换赛事时只采用最后一次请求的结果
let detailRequest = 0

function stepClass(index) {
  if (index + 1 < currentStep.value) return 'done'
  return index + 1 === currentStep.value ? 'on' : ''
}

async function loadEvents() {
  try {
    const { data } = await eventApi.list({ page_size: 100 })
    events.value = data.results
  } catch (error) {
    events.value = []
    eventsError.value = error.message
  }
}

/** 取所选赛事的详情；返回是否取到。中途又换了赛事时，这次的结果作废 */
async function loadDetail() {
  const id = selectedId.value
  const request = ++detailRequest
  if (!id) {
    detail.value = null
    detailError.value = ''
    return false
  }
  detailLoading.value = true
  detailError.value = ''
  try {
    const { data } = await eventApi.detail(id)
    if (request !== detailRequest) return false
    detail.value = data
    return true
  } catch (error) {
    if (request !== detailRequest) return false
    detail.value = null
    detailError.value = error.message
    return false
  } finally {
    if (request === detailRequest) detailLoading.value = false
  }
}

/** 取回本人的全部报名（每页 100 条，最多取 5 页）。取不到时按没有报名处理，由服务端在提交时兜底校验 */
async function loadRecords() {
  const rows = []
  try {
    for (let page = 1; page <= 5; page++) {
      const { data } = await registrationApi.mine({ page, page_size: 100 })
      rows.push(...data.results)
      if (!data.next) break
    }
  } catch {
    records.value = []
    return
  }
  records.value = rows
}

function changeMinePage(next) {
  minePage.value = next
  loadMine()
}

async function loadMine() {
  mineLoading.value = true
  mineError.value = ''
  try {
    const { data } = await registrationApi.mine({ page: minePage.value, page_size: PAGE_SIZE })
    mine.value = data.results
    mineCount.value = data.count
  } catch (error) {
    // 记录变少后当前页可能超出范围（404），回到第一页
    if (error.status === 404 && minePage.value > 1) {
      minePage.value = 1
      await loadMine()
      return
    }
    mine.value = []
    mineCount.value = 0
    mineError.value = error.message
  } finally {
    mineLoading.value = false
  }
}

/** 换一场赛事：写进地址栏，详情随之刷新 */
function selectEvent(id) {
  const query = { ...route.query }
  if (id) query.event = String(id)
  else delete query.event
  router.replace({ name: 'registration', query })
}

// 不在报名时间之内的简短说法，键是服务端给出的 registration_state（能报名时是 open，不在其中）
const CLOSED_LABELS = { not_started: '未开始', closed: '已截止', not_open: '未开放' }

/** 不在报名时间之内的提示。能不能报由服务端判断，这里只按它给出的原因补上开始或截止时间 */
function closedNotice(event) {
  const state = event.registration_state
  if (state === 'not_started') {
    return `报名于 ${formatRegistrationTime(event.reg_start)} 开始，现在还不能提交报名。`
  }
  if (state === 'closed') {
    return `报名已于 ${formatRegistrationTime(event.reg_deadline)} 截止，现在不能提交报名。`
  }
  return '该赛事暂未开放报名，现在不能提交报名。'
}

/** 一个项目现在能不能勾选；不能时给出原因标签 */
function pickState(item) {
  if (activeItemIds.value.has(item.id)) return { disabled: true, tag: '已报名' }
  if (item.is_full) return { disabled: true, tag: '已满' }
  // 剩下的名额已被本次勾选占满时，别的项目不再可选
  const limitReached = !selected.value.includes(item.id) && selected.value.length >= remaining.value
  return { disabled: limitReached, tag: '' }
}

function toggleItem(item, checked) {
  if (!checked) {
    selected.value = selected.value.filter((id) => id !== item.id)
    return
  }
  if (pickState(item).disabled) return
  selected.value = [...selected.value, item.id]
}

function itemMeta(item) {
  return [
    item.group_name,
    item.format,
    item.rank_rule_label,
    `限报 ${item.max_entries} 人`,
    `已报 ${item.registered}`,
  ]
    .filter(Boolean)
    .join(' · ')
}

function resetErrors() {
  errors.unit = ''
  formErrors.value = []
}

async function submit() {
  resetErrors()
  const unit = form.unit.trim()
  const found = validateFields(
    { unit },
    { unit: [rules.required(UNIT_LABEL), rules.maxLength(100, UNIT_LABEL)] },
  )
  if (found.unit) {
    errors.unit = found.unit
    focusFirstInvalid(formRef)
    return
  }
  submitting.value = true
  try {
    const { data } = await registrationApi.submit({ item_ids: selected.value, unit })
    toast.success(`报名已提交，报名编号：${data.reg_nos.join('、')}，请等待管理员审核`)
    selected.value = []
    await Promise.all([loadDetail(), loadRecords(), loadMine()])
  } catch (error) {
    // 409：任何一项不通过，整次都没保存；接口指出是哪个项目、什么原因
    if (error.code === 409 && error.data?.reason) {
      formErrors.value = [`${error.data.item_name || '所选项目'}：${error.data.reason}`]
      await Promise.all([loadDetail(), loadRecords()])
      return
    }
    // 400：字段校验（单位、项目编号等）；其余错误直接显示 message
    const split = splitApiError(error, ['unit'])
    errors.unit = split.fieldErrors.unit || ''
    formErrors.value = split.formErrors
    if (errors.unit) focusFirstInvalid(formRef)
  } finally {
    submitting.value = false
  }
}

// 勾选的项目里已经不能报的（刚被占满、或本人已报上）自动去掉，免得留着勾选却提交不了
watch([activeItemIds, items], () => {
  const blocked = (id) =>
    activeItemIds.value.has(id) || items.value.find((item) => item.id === id)?.is_full
  const kept = selected.value.filter((id) => !blocked(id))
  if (kept.length !== selected.value.length) selected.value = kept
})

onMounted(async () => {
  form.unit = user.value.unit || ''
  // 地址栏里已经指定赛事时，详情不必等列表与报名记录取回，同时请求
  const preparing = Promise.all([loadEvents(), loadRecords(), loadMine()])
  await Promise.all([preparing, selectedId.value ? loadDetail() : Promise.resolve()])
  if (selectedId.value) return
  // 没指定赛事时，默认选第一场开放报名的赛事
  const opened = events.value.find((event) => event.registration_open)
  if (opened) selectEvent(opened.id)
})

// 换赛事后清空勾选与提示，重新取项目
watch(selectedId, () => {
  selected.value = []
  resetErrors()
  loadDetail()
})
</script>

<template>
  <div>
    <ol class="steps">
      <li v-for="(title, index) in STEPS" :key="title" :class="stepClass(index)">
        <i>{{ index + 1 }}</i>{{ title }}
      </li>
    </ol>

    <div v-if="formErrors.length" class="form-alert" role="alert">
      <ul><li v-for="message in formErrors" :key="message">{{ message }}</li></ul>
    </div>

    <div class="grid">
      <div class="col-8">
        <div v-if="detail && !isOpen" class="alert mb12" role="status">
          <Icon name="clock" small /><span>{{ closedNotice(detail) }}</span>
        </div>

        <section class="card">
          <div class="card-head">
            <div class="pick-head">
              <div class="card-title">选择项目</div>
              <div class="card-sub">
                {{ detail ? `${detail.name} · 每人限报 ${entryLimit} 个单项，项目满员后不可再报` : '先选择赛事，再勾选要参加的项目' }}
              </div>
            </div>
            <div class="row">
              <span v-if="detailLoading" class="row small muted" role="status">
                <span class="spinner spinner-sm" aria-hidden="true"></span>加载中…
              </span>
              <select v-model="eventChoice" class="select event-select" aria-label="选择赛事">
                <option v-if="!eventOptions.length" value="" disabled>暂无赛事</option>
                <option v-else-if="!selectedId" value="" disabled>请选择赛事</option>
                <option v-if="selectedId && !selectionListed" :value="String(selectedId)" disabled>所选赛事不可用</option>
                <option v-for="event in eventOptions" :key="event.id" :value="String(event.id)">
                  {{ event.name }}（{{ event.registration_open ? '报名中' : CLOSED_LABELS[event.registration_state] || '未开放' }}）
                </option>
              </select>
            </div>
          </div>

          <div v-if="eventsError && !eventOptions.length" class="state">
            <Icon name="refresh" />
            <div class="state-title">赛事加载失败</div>
            <p>{{ eventsError }}</p>
            <button type="button" class="btn" @click="loadEvents">重试</button>
          </div>
          <div v-else-if="detailLoading && !detail" class="state" role="status">
            <span class="spinner" aria-hidden="true"></span>加载中…
          </div>
          <div v-else-if="detailError" class="state">
            <Icon name="refresh" />
            <div class="state-title">项目加载失败</div>
            <p>{{ detailError }}</p>
            <button type="button" class="btn" @click="loadDetail">重试</button>
          </div>
          <div v-else-if="!detail" class="state">
            <Icon name="trophy" />
            <div class="state-title">{{ eventOptions.length ? '请选择赛事' : '暂无赛事' }}</div>
            <p>{{ eventOptions.length ? '在右上方的下拉框里选择一场赛事，查看它的比赛项目。' : '赛事发布后，可以在这里报名。' }}</p>
          </div>
          <div v-else class="card-body" :aria-busy="detailLoading">
            <div v-if="remaining === 0" class="alert mb12">
              <Icon name="clipboard" small /><span>您在本赛事已报满 {{ entryLimit }} 个项目，不能再报。</span>
            </div>
            <div v-if="!items.length" class="state">
              <Icon name="clipboard" />
              <div class="state-title">比赛项目待发布</div>
              <p>管理员维护好比赛项目后就可以报名。</p>
            </div>
            <div v-else class="pick">
              <label
                v-for="item in items"
                :key="item.id"
                class="pick-item"
                :class="{ 'is-off': pickState(item).disabled }"
              >
                <span class="pick-text">
                  <span class="strong">{{ item.name }}</span>
                  <span class="small muted">{{ itemMeta(item) }}</span>
                  <span v-if="rejectedHint[item.id]" class="small muted">
                    上次被驳回：{{ rejectedHint[item.id] }}，可重新报名
                  </span>
                </span>
                <span class="row">
                  <BaseTag v-if="pickState(item).tag" :label="pickState(item).tag" />
                  <input
                    type="checkbox"
                    :checked="selected.includes(item.id)"
                    :disabled="pickState(item).disabled || !isOpen || submitting"
                    :aria-label="`选择${item.name}`"
                    @change="toggleItem(item, $event.target.checked)"
                  >
                </span>
              </label>
            </div>
          </div>
        </section>

        <section class="card mt16">
          <div class="card-head">
            <div>
              <div class="card-title">报名信息</div>
              <div class="card-sub">与学籍信息保持一致，便于资格审查与成绩登记</div>
            </div>
            <div></div>
          </div>
          <div class="card-body">
            <!-- 提交按钮在右侧的「报名确认」里，通过 form 属性关联到这张表单 -->
            <form id="registration-info" ref="formRef" novalidate @submit.prevent="submit">
              <div class="form-grid">
                <FormField label="姓名" :hint="user.real_name ? '' : MISSING_HINT">
                  <template #default="{ control }">
                    <input v-bind="control" class="input" type="text" :value="user.real_name || ''" readonly :placeholder="MISSING">
                  </template>
                </FormField>
                <FormField label="学号" :hint="user.student_no ? '' : MISSING_HINT">
                  <template #default="{ control }">
                    <input v-bind="control" class="input" type="text" :value="user.student_no || ''" readonly :placeholder="MISSING">
                  </template>
                </FormField>
                <FormField label="学院 / 单位" required :error="errors.unit" hint="记在报名记录上，作为参赛时的代表单位">
                  <template #default="{ control }">
                    <input
                      v-bind="control"
                      v-model="form.unit"
                      class="input"
                      type="text"
                      maxlength="100"
                      placeholder="如：信息工程学院"
                      @input="errors.unit = ''"
                    >
                  </template>
                </FormField>
                <FormField label="联系电话" :hint="user.phone ? '' : MISSING_HINT">
                  <template #default="{ control }">
                    <input v-bind="control" class="input" type="text" :value="user.phone || ''" readonly :placeholder="MISSING">
                  </template>
                </FormField>
              </div>
            </form>
          </div>
        </section>
      </div>

      <div class="col-4">
        <aside class="sticky-aside">
          <section class="card">
            <div class="card-head">
              <div><div class="card-title">报名确认</div></div>
              <div></div>
            </div>
            <div class="card-body">
              <div class="summary">
                <div><span class="muted">赛事</span><b>{{ detail?.name || '—' }}</b></div>
                <div>
                  <span class="muted">已选项目</span>
                  <b>{{ chosenItems.length ? `${chosenNames}（${chosenItems.length} / ${entryLimit}）` : '尚未选择' }}</b>
                </div>
                <div><span class="muted">代表单位</span><b>{{ form.unit.trim() || '—' }}</b></div>
              </div>
              <div class="alert mt16">
                <Icon name="megaphone" small /><span>提交后由管理员审核，审核结果在「我的报名」中查看；审核通过后编入赛程。</span>
              </div>
              <div class="mt16">
                <button
                  type="submit"
                  form="registration-info"
                  class="btn btn-primary"
                  :disabled="!chosenItems.length || !isOpen || submitting"
                >
                  <Icon name="send" small />{{ submitting ? '提交中…' : '提交报名' }}
                </button>
              </div>
            </div>
          </section>
        </aside>
      </div>
    </div>

    <section class="card mt16">
      <div class="card-head">
        <div><div class="card-title">我的报名记录</div></div>
        <span v-if="mineLoading" class="row small muted" role="status">
          <span class="spinner spinner-sm" aria-hidden="true"></span>加载中…
        </span>
        <div v-else></div>
      </div>

      <div v-if="mineLoading && !mine.length" class="state" role="status">
        <span class="spinner" aria-hidden="true"></span>加载中…
      </div>
      <div v-else-if="mineError" class="state">
        <Icon name="refresh" />
        <div class="state-title">加载失败</div>
        <p>{{ mineError }}</p>
        <button type="button" class="btn" @click="loadMine">重试</button>
      </div>
      <div v-else-if="!mine.length" class="state">
        <Icon name="clipboard" />
        <div class="state-title">还没有报名记录</div>
        <p>勾选项目并提交后，记录会显示在这里。</p>
      </div>
      <div v-else class="table-wrap" :aria-busy="mineLoading">
        <table class="tbl">
          <thead>
            <tr>
              <th scope="col">报名编号</th>
              <th scope="col">赛事</th>
              <th scope="col">项目</th>
              <th scope="col">提交时间</th>
              <th scope="col">状态</th>
              <th scope="col">审核意见</th>
            </tr>
          </thead>
          <tbody>
            <tr v-for="record in mine" :key="record.id">
              <td class="num">{{ record.reg_no }}</td>
              <td>{{ record.event_name }}</td>
              <td>{{ record.item_name }}</td>
              <td>{{ formatDateTime(record.submitted_at) }}</td>
              <td><BaseTag :label="record.status" :variant="STATUS_TAG[record.status] ?? ''" /></td>
              <td>{{ record.review_remark || '—' }}</td>
            </tr>
          </tbody>
        </table>
      </div>

      <div v-if="!mineLoading && !mineError" class="pager">
        <span>共 {{ formatCount(mineCount) }} 条</span>
        <BasePagination :page="minePage" :page-size="PAGE_SIZE" :total="mineCount" @change="changeMinePage" />
      </div>
    </section>
  </div>
</template>

<style scoped>
/* 原型样式表里没有的几处结构样式：只用已有的令牌，不新增颜色值 */
.event-select{width:260px;max-width:100%;flex:none}
.pick-head{min-width:0}
.pick-text{display:flex;flex-direction:column;gap:2px;min-width:0}
/* 不能勾选的项目：底色与只读输入框一致，文字退为次要色 */
.pick-item.is-off{cursor:not-allowed;background:var(--surface-2)}
.pick-item.is-off .strong{color:var(--ink-2)}
.summary b{text-align:right;min-width:0;overflow-wrap:anywhere}
</style>
