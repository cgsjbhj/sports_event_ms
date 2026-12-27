<script setup>
// 赛事管理（原型 admin_events.html）：左侧是赛事列表与「新建 / 编辑赛事」表单，右侧是所选赛事的比赛项目表（F-05、F-06）。
// 所选赛事记在地址的 event 参数里，刷新或回到本页时还能恢复。
// 赛事状态由管理员维护，保存后接口会按比赛日期自动变更，表单与列表都以接口返回的为准。
import { computed, nextTick, onMounted, reactive, ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'

import BasePagination from '@/components/base_pagination.vue'
import BaseTag from '@/components/base_tag.vue'
import ConfirmDialog from '@/components/confirm_dialog.vue'
import EventItemFormDialog from '@/components/event_item_form_dialog.vue'
import FormField from '@/components/form_field.vue'
import Icon from '@/components/base_icon.vue'
import { toast } from '@/components/toast'
import { eventApi } from '@/api/event'
import { focusFirstInvalid, splitApiError } from '@/utils/form_errors'
import { formatDate, formatDateRange, formatCount } from '@/utils/format'
import { rules, validateFields } from '@/utils/validators'

const EVENT_PAGE_SIZE = 10
const NOT_STARTED = '未开始'
const STATUS_OPTIONS = ['进行中', '报名中', '未开始', '已结束']
// 赛事状态的标签配色（原型：进行中、报名中用蓝，未开始、已结束用灰）
const STATUS_TAG = { 进行中: 'brand', 报名中: 'brand' }
// 表单字段名与接口字段名一致，400 的提示才能放回对应字段的下方；
// 报名开始、报名截止在表单里填的是日期，提交时换成当天开始与结束的时刻
const FIELDS = [
  'name',
  'start_date',
  'end_date',
  'venue',
  'organizer',
  'reg_start',
  'reg_deadline',
  'status',
  'description',
]
const EMPTY_FORM = {
  name: '',
  start_date: '',
  end_date: '',
  venue: '',
  organizer: '',
  reg_start: '',
  reg_deadline: '',
  status: NOT_STARTED,
  description: '',
}

const route = useRoute()
const router = useRouter()

// ── 赛事列表 ──
const statusFilter = ref('')
const appliedStatus = ref('')
const events = ref([])
const eventPage = ref(1)
const eventCount = ref(0)
const loadingEvents = ref(false)
const eventsError = ref('')

// ── 所选赛事（右侧比赛项目表对应的赛事）──
const selectedId = ref(Number(route.query.event) || null)
const detail = ref(null)
const detailLoading = ref(false)
const detailError = ref('')
// 请求序号：快速切换赛事时只采用最后一次请求的结果
let detailRequest = 0
// 刚保存的那场赛事：即使它不在当前页的列表里（比如被状态筛选筛掉）也保持选中
let keepSelectionId = null

// ── 赛事表单 ──
// editingId 为 null 表示正在新建；editingData 是表单所编辑赛事的最新数据，点「重置」时用
const editingId = ref(selectedId.value)
const editingData = ref(null)
const formRef = ref(null)
const form = reactive({ ...EMPTY_FORM })
const errors = reactive(Object.fromEntries(FIELDS.map((field) => [field, ''])))
const formErrors = ref([])
const saving = ref(false)

// ── 删除赛事 ──
const deleteTarget = ref(null)
const deleting = ref(false)
const deleteError = ref('')

// ── 比赛项目 ──
const itemEditor = reactive({ open: false, item: null })
const itemDeleteTarget = ref(null)
const itemDeleting = ref(false)
const itemDeleteError = ref('')

const isEdit = computed(() => editingId.value !== null)
const formTitle = computed(() => (isEdit.value ? '编辑赛事' : '新建赛事'))
// 右侧卡片头与项目对话框要用的所选赛事：列表里能找到就用列表项，被筛选掉时用详情
const selectedEvent = computed(
  () => events.value.find((event) => event.id === selectedId.value) ?? detail.value,
)
const deleteMessage = computed(() => {
  const event = deleteTarget.value
  return event ? `确定删除赛事「${event.name}」？它下面的比赛项目会一并删除，删除后不可恢复。` : ''
})
const itemDeleteMessage = computed(() => {
  const item = itemDeleteTarget.value
  return item ? `确定删除比赛项目「${item.name}」（${item.group_name}）？删除后不可恢复。` : ''
})

// 与后端 EventCreateSerializer 的校验一致。日期都是「YYYY-MM-DD」，直接比字符串就是时间先后
const FIELD_RULES = {
  name: [rules.required('赛事名称'), rules.maxLength(100, '赛事名称')],
  start_date: [rules.required('开始日期')],
  end_date: [
    rules.required('结束日期'),
    (value, values) => (!value || !values.start_date || value >= values.start_date ? '' : '结束日期不能早于开始日期'),
  ],
  venue: [rules.maxLength(100, '比赛地点')],
  organizer: [rules.maxLength(100, '主办单位')],
  reg_deadline: [
    (value, values) => (value || !values.reg_start ? '' : '填写了报名开始日期时，须同时填写报名截止日期'),
    (value, values) => (!value || !values.start_date || value < values.start_date ? '' : '报名截止日期须早于开始日期'),
  ],
  // 允许开始与截止是同一天：提交时开始取当天 00:00、截止取当天 23:59:59，与后端按时刻比较的规则一致
  reg_start: [
    (value, values) => (!value || !values.reg_deadline || value <= values.reg_deadline ? '' : '报名开始日期须早于报名截止日期'),
  ],
  status: [rules.requiredChoice('赛事状态')],
  description: [rules.maxLength(2000, '赛事简介')],
}

function clearErrors() {
  for (const field of FIELDS) errors[field] = ''
  formErrors.value = []
}

function fillForm(source) {
  Object.assign(form, {
    name: source.name ?? '',
    start_date: formatDate(source.start_date),
    end_date: formatDate(source.end_date),
    venue: source.venue ?? '',
    organizer: source.organizer ?? '',
    reg_start: formatDate(source.reg_start),
    reg_deadline: formatDate(source.reg_deadline),
    status: source.status ?? '',
    description: source.description ?? '',
  })
}

/** 让表单改为编辑 event；传 null 表示新建 */
function setEditing(event) {
  editingId.value = event?.id ?? null
  editingData.value = event ?? null
  clearErrors()
  if (event) fillForm(event)
  else Object.assign(form, EMPTY_FORM)
}

/** 页头与空状态里的「新建赛事」：表单切到新建，并把焦点移过去（页面随之滚到表单） */
async function startCreate() {
  setEditing(null)
  await nextTick()
  formRef.value?.querySelector('[data-autofocus]')?.focus()
}

/** 把选中的赛事写进地址，刷新或回到本页时还能恢复 */
function syncRoute() {
  const query = { ...route.query }
  if (selectedId.value) query.event = String(selectedId.value)
  else delete query.event
  router.replace({ query })
}

/** 清空右侧的比赛项目，并作废还在路上的详情请求（如所选赛事刚被删除） */
function clearDetail() {
  detailRequest += 1
  detail.value = null
  detailLoading.value = false
  detailError.value = ''
}

async function loadDetail() {
  const id = selectedId.value
  const request = ++detailRequest
  if (!id) {
    detail.value = null
    return
  }
  detailLoading.value = true
  detailError.value = ''
  try {
    const { data } = await eventApi.detail(id)
    // 期间切换了所选赛事：丢弃这次过期的响应
    if (request !== detailRequest) return
    detail.value = data
  } catch (error) {
    if (request !== detailRequest) return
    detail.value = null
    detailError.value = error.message
  } finally {
    if (request === detailRequest) detailLoading.value = false
  }
}

/**
 * 选中一场赛事，右侧随之显示它的比赛项目。
 * edit 为真（点击列表行）时表单切换成这场赛事；为假（翻页、改筛选后的自动改选）时不动正在填写的新建表单。
 */
async function selectEvent(event, edit = true) {
  selectedId.value = event?.id ?? null
  syncRoute()
  if (edit || editingId.value !== null) setEditing(event)
  await loadDetail()
}

/** 列表取回后核对所选赛事：保持选中，或改选本页的第一场 */
async function reconcileSelection() {
  const current = events.value.find((event) => event.id === selectedId.value)
  if (current) {
    // 列表项是刚取回的最新数据：表单编辑的正是它时一并刷新
    if (editingId.value === current.id) {
      editingData.value = current
      fillForm(current)
    }
    // 进入页面时详情已经在取，不重复请求
    if (detailLoading.value && !detail.value) return
    await loadDetail()
  } else if (selectedId.value && selectedId.value === keepSelectionId) {
    // 刚保存的赛事不在当前页（比如被状态筛选筛掉）：保持选中
    await loadDetail()
  } else {
    // 没有选中的赛事，或它已不在本页（被删除、翻页、改了筛选）：改选本页第一场
    await selectEvent(events.value[0] ?? null, false)
  }
}

async function loadEvents() {
  loadingEvents.value = true
  eventsError.value = ''
  try {
    const params = { page: eventPage.value, page_size: EVENT_PAGE_SIZE }
    if (appliedStatus.value) params.status = appliedStatus.value
    const { data } = await eventApi.list(params)
    events.value = data.results
    eventCount.value = data.count
    await reconcileSelection()
  } catch (error) {
    // 翻到后面几页后赛事变少，这一页已经不存在：接口返回 404，回到第一页重来
    if (error.status === 404 && eventPage.value > 1) {
      eventPage.value = 1
      await loadEvents()
      return
    }
    events.value = []
    eventCount.value = 0
    eventsError.value = error.message
    // 列表取不到时，地址里指定的赛事仍按编号取详情
    if (selectedId.value) await loadDetail()
  } finally {
    loadingEvents.value = false
  }
}

function searchEvents() {
  appliedStatus.value = statusFilter.value
  eventPage.value = 1
  loadEvents()
}

function clearStatusFilter() {
  statusFilter.value = ''
  searchEvents()
}

function changeEventPage(next) {
  eventPage.value = next
  loadEvents()
}

function resetForm() {
  clearErrors()
  if (editingData.value) fillForm(editingData.value)
  else Object.assign(form, EMPTY_FORM)
}

async function submit() {
  clearErrors()
  const values = {
    name: form.name.trim(),
    start_date: form.start_date,
    end_date: form.end_date,
    venue: form.venue.trim(),
    organizer: form.organizer.trim(),
    reg_start: form.reg_start,
    reg_deadline: form.reg_deadline,
    status: form.status,
    description: form.description.trim(),
  }
  const found = validateFields(values, FIELD_RULES)
  if (Object.keys(found).length) {
    Object.assign(errors, found)
    focusFirstInvalid(formRef)
    return
  }
  // 报名按日期填：开始日期当天 00:00 开始，截止日期当天 23:59:59 为止；留空传 null。
  // 日期没改动时原样传回原来的时间：库里要是存着别的时刻（如经接口设成 09:00），不该因为改了别的字段被抹成整点
  const original = editingData.value
  const registrationTime = (field, midnight) => {
    if (!values[field]) return null
    if (original && formatDate(original[field]) === values[field]) return original[field]
    return `${values[field]}T${midnight}`
  }
  const payload = {
    name: values.name,
    start_date: values.start_date,
    end_date: values.end_date,
    venue: values.venue,
    organizer: values.organizer,
    reg_start: registrationTime('reg_start', '00:00:00'),
    reg_deadline: registrationTime('reg_deadline', '23:59:59'),
    status: values.status,
    description: values.description,
  }
  const id = editingId.value
  saving.value = true
  keepSelectionId = null
  try {
    const { data } = await (id !== null ? eventApi.update(id, payload) : eventApi.create(payload))
    toast.success(id !== null ? '修改成功' : '发布成功')
    if (data.status !== values.status) {
      toast.info(`按比赛日期，赛事状态已自动变更为「${data.status}」`)
    }
    // 以接口返回的为准回填表单，并选中新保存的这场赛事
    selectedId.value = data.id
    editingId.value = data.id
    editingData.value = data
    fillForm(data)
    syncRoute()
    eventPage.value = 1
    keepSelectionId = data.id
    await loadEvents()
  } catch (error) {
    // 400：字段校验
    const split = splitApiError(error, FIELDS)
    Object.assign(errors, split.fieldErrors)
    formErrors.value = split.formErrors
    if (Object.keys(split.fieldErrors).length) focusFirstInvalid(formRef)
  } finally {
    keepSelectionId = null
    saving.value = false
  }
}

function askDelete() {
  deleteError.value = ''
  deleteTarget.value = editingData.value
}

function cancelDelete() {
  if (!deleting.value) deleteTarget.value = null
}

async function confirmDelete() {
  const target = deleteTarget.value
  if (!target) return
  deleting.value = true
  deleteError.value = ''
  try {
    const { message } = await eventApi.remove(target.id)
    deleteTarget.value = null
    toast.success(message || '删除成功')
    // 删掉的正是所选与正在编辑的赛事：右侧立刻清空、表单回到新建，列表重新载入后改选本页第一场
    selectedId.value = null
    clearDetail()
    setEditing(null)
    eventPage.value = 1
    await loadEvents()
  } catch (error) {
    // 409：该赛事已有报名，不能删除；显示在对话框里
    deleteError.value = error.message
  } finally {
    deleting.value = false
  }
}

function openItemCreate() {
  itemEditor.item = null
  itemEditor.open = true
}

function openItemEditor(item) {
  itemEditor.item = item
  itemEditor.open = true
}

function closeItemEditor() {
  itemEditor.open = false
}

async function onItemSaved() {
  closeItemEditor()
  await loadDetail()
}

function askDeleteItem(item) {
  itemDeleteError.value = ''
  itemDeleteTarget.value = item
}

function cancelDeleteItem() {
  if (!itemDeleting.value) itemDeleteTarget.value = null
}

async function confirmDeleteItem() {
  const target = itemDeleteTarget.value
  if (!target) return
  itemDeleting.value = true
  itemDeleteError.value = ''
  try {
    const { message } = await eventApi.removeItem(target.id)
    itemDeleteTarget.value = null
    toast.success(message || '删除成功')
    await loadDetail()
  } catch (error) {
    // 409：该项目已有报名，不能删除；显示在对话框里
    itemDeleteError.value = error.message
  } finally {
    itemDeleting.value = false
  }
}

onMounted(() => {
  loadEvents()
  // 地址里带着所选赛事时先单独取详情，右侧不必等列表返回
  if (selectedId.value) loadDetail()
})
</script>

<template>
  <div>
    <div class="page-head">
      <div>
        <h1>赛事管理</h1>
        <p>维护赛事基本信息与比赛项目</p>
      </div>
      <div class="page-actions">
        <button type="button" class="btn btn-primary" @click="startCreate"><Icon name="plus" small />新建赛事</button>
      </div>
    </div>

    <div class="grid">
      <div class="col-5">
        <section class="card">
          <div class="card-head">
            <div><div class="card-title">赛事列表</div></div>
            <select v-model="statusFilter" class="select" aria-label="按赛事状态筛选" @change="searchEvents">
              <option value="">全部状态</option>
              <option v-for="status in STATUS_OPTIONS" :key="status" :value="status">{{ status }}</option>
            </select>
          </div>

          <div v-if="loadingEvents && !events.length" class="state" role="status">
            <span class="spinner" aria-hidden="true"></span>加载中…
          </div>
          <div v-else-if="eventsError" class="state">
            <Icon name="refresh" />
            <div class="state-title">加载失败</div>
            <p>{{ eventsError }}</p>
            <button type="button" class="btn" @click="loadEvents">重试</button>
          </div>
          <div v-else-if="!events.length" class="state">
            <Icon name="trophy" />
            <div class="state-title">{{ appliedStatus ? `没有「${appliedStatus}」的赛事` : '暂无赛事' }}</div>
            <button v-if="appliedStatus" type="button" class="btn" @click="clearStatusFilter">显示全部赛事</button>
          </div>
          <div v-else class="table-wrap" :aria-busy="loadingEvents">
            <table class="tbl">
              <tbody>
                <tr
                  v-for="event in events"
                  :key="event.id"
                  class="event-row"
                  :class="{ top: event.id === selectedId }"
                  @click="selectEvent(event)"
                >
                  <td class="check-cell">
                    <Icon v-if="event.id === selectedId" name="check" />
                  </td>
                  <td>
                    <button type="button" class="event-name" @click.stop="selectEvent(event)">{{ event.name }}</button>
                  </td>
                  <td>{{ formatDateRange(event.start_date, event.end_date) }}</td>
                  <td><BaseTag :label="event.status" :variant="STATUS_TAG[event.status] ?? ''" /></td>
                </tr>
              </tbody>
            </table>
          </div>

          <div v-if="!loadingEvents && !eventsError" class="pager">
            <span>共 {{ formatCount(eventCount) }} 场赛事</span>
            <BasePagination
              :page="eventPage"
              :page-size="EVENT_PAGE_SIZE"
              :total="eventCount"
              @change="changeEventPage"
            />
          </div>
        </section>

        <section class="card mt16">
          <div class="card-head">
            <div><div class="card-title">{{ formTitle }}</div></div>
            <div></div>
          </div>
          <form ref="formRef" class="card-body" novalidate @submit.prevent="submit">
            <div v-if="formErrors.length" class="form-alert" role="alert">
              <ul><li v-for="message in formErrors" :key="message">{{ message }}</li></ul>
            </div>
            <div class="form-grid">
              <FormField label="赛事名称" required :error="errors.name">
                <template #default="{ control }">
                  <input v-bind="control" v-model="form.name" class="input" type="text" maxlength="100" data-autofocus />
                </template>
              </FormField>
              <FormField label="开始日期" required :error="errors.start_date">
                <template #default="{ control }">
                  <input v-bind="control" v-model="form.start_date" class="input" type="date" />
                </template>
              </FormField>
              <FormField label="结束日期" required :error="errors.end_date">
                <template #default="{ control }">
                  <input v-bind="control" v-model="form.end_date" class="input" type="date" />
                </template>
              </FormField>
              <FormField label="比赛地点" :error="errors.venue" hint="选填，如：校田径场">
                <template #default="{ control }">
                  <input v-bind="control" v-model="form.venue" class="input" type="text" maxlength="100" />
                </template>
              </FormField>
              <FormField label="主办单位" :error="errors.organizer" hint="选填">
                <template #default="{ control }">
                  <input v-bind="control" v-model="form.organizer" class="input" type="text" maxlength="100" />
                </template>
              </FormField>
              <FormField label="报名开始日期" :error="errors.reg_start" hint="选填；到了这一天自动转为「报名中」">
                <template #default="{ control }">
                  <input v-bind="control" v-model="form.reg_start" class="input" type="date" />
                </template>
              </FormField>
              <FormField label="报名截止日期" :error="errors.reg_deadline" hint="选填；当天 24:00 截止">
                <template #default="{ control }">
                  <input v-bind="control" v-model="form.reg_deadline" class="input" type="date" />
                </template>
              </FormField>
              <FormField label="赛事状态" required :error="errors.status">
                <template #default="{ control }">
                  <select v-bind="control" v-model="form.status" class="select">
                    <option v-for="status in STATUS_OPTIONS" :key="status" :value="status">{{ status }}</option>
                  </select>
                </template>
              </FormField>
              <FormField class="span-2" label="赛事简介" :error="errors.description" hint="选填">
                <template #default="{ control }">
                  <textarea v-bind="control" v-model="form.description" class="input" rows="3" maxlength="2000"></textarea>
                </template>
              </FormField>
            </div>
            <p class="small muted mt12">
              保存后状态会按日期自动变更：到了报名开始时间转「报名中」，开赛转「进行中」，结束转「已结束」，过了报名截止时间转回「未开始」。
            </p>
            <div class="between mt16">
              <button v-if="isEdit" type="button" class="btn btn-danger" :disabled="saving || !editingData" @click="askDelete">
                <Icon name="x" small />删除
              </button>
              <span v-else></span>
              <span class="row">
                <button type="button" class="btn" :disabled="saving" @click="resetForm">重置</button>
                <button type="submit" class="btn btn-primary" :disabled="saving">
                  <Icon name="check" small />{{ saving ? '保存中…' : '保存' }}
                </button>
              </span>
            </div>
          </form>
        </section>
      </div>

      <section class="card col-7">
        <div class="card-head">
          <div>
            <div class="card-title">比赛项目{{ selectedEvent ? ` · ${selectedEvent.name}` : '' }}</div>
            <div class="card-sub">{{ detail ? `共 ${formatCount(detail.item_count)} 个项目` : '' }}</div>
          </div>
          <span class="row">
            <span v-if="detailLoading && detail" class="row small muted" role="status">
              <span class="spinner spinner-sm" aria-hidden="true"></span>加载中…
            </span>
            <button
              type="button"
              class="btn btn-primary btn-sm"
              :disabled="!detail || detailLoading"
              @click="openItemCreate"
            >
              <Icon name="plus" small />新增项目
            </button>
          </span>
        </div>

        <div v-if="detailError" class="state">
          <Icon name="refresh" />
          <div class="state-title">加载失败</div>
          <p>{{ detailError }}</p>
          <button type="button" class="btn" @click="loadDetail">重试</button>
        </div>
        <div v-else-if="eventsError && !detail" class="state">
          <Icon name="refresh" />
          <div class="state-title">赛事列表加载失败</div>
          <p>重新载入赛事列表后，这里会显示所选赛事的比赛项目。</p>
          <button type="button" class="btn" @click="loadEvents">重试</button>
        </div>
        <!-- 列表或详情还在取：先显示加载状态，不提前下「没有赛事」的结论 -->
        <div v-else-if="!detail && (detailLoading || loadingEvents)" class="state" role="status">
          <span class="spinner" aria-hidden="true"></span>加载中…
        </div>
        <div v-else-if="!detail" class="state">
          <Icon name="trophy" />
          <div class="state-title">列表里还没有赛事</div>
          <p>先新建一场赛事，再为它添加比赛项目。</p>
          <button type="button" class="btn" @click="startCreate"><Icon name="plus" small />新建赛事</button>
        </div>
        <div v-else-if="!detail.items.length" class="state">
          <Icon name="clipboard" />
          <div class="state-title">这场比赛还没有比赛项目</div>
          <p>添加项目后，运动员才能报名。</p>
          <button type="button" class="btn" @click="openItemCreate"><Icon name="plus" small />新增项目</button>
        </div>
        <div v-else class="table-wrap" :aria-busy="detailLoading">
          <table class="tbl">
            <thead>
              <tr>
                <th scope="col">项目名称</th>
                <th scope="col">组别</th>
                <th scope="col">赛制</th>
                <th scope="col">排名规则</th>
                <th scope="col" class="num">限报</th>
                <th scope="col" class="num">已报</th>
                <th scope="col">操作</th>
              </tr>
            </thead>
            <tbody>
              <tr v-for="item in detail.items" :key="item.id">
                <td><span class="strong">{{ item.name }}</span></td>
                <td>{{ item.group_name }}</td>
                <td>{{ item.format || '—' }}</td>
                <td>{{ item.rank_rule_label }}</td>
                <td class="num">{{ item.max_entries }}</td>
                <td class="num">
                  <span class="num-cell">
                    {{ item.registered }}
                    <BaseTag v-if="item.is_full" label="已满" variant="crit" />
                  </span>
                </td>
                <td>
                  <span class="ops">
                    <button type="button" class="btn btn-link btn-sm" @click="openItemEditor(item)">编辑</button>
                    <button type="button" class="btn btn-link btn-sm danger" @click="askDeleteItem(item)">删除</button>
                  </span>
                </td>
              </tr>
            </tbody>
          </table>
        </div>
      </section>
    </div>

    <EventItemFormDialog
      :open="itemEditor.open"
      :item="itemEditor.item"
      :event="selectedEvent"
      @close="closeItemEditor"
      @saved="onItemSaved"
    />
    <ConfirmDialog
      :open="Boolean(deleteTarget)"
      title="删除赛事"
      :message="deleteMessage"
      confirm-text="删除"
      danger
      :loading="deleting"
      :error="deleteError"
      @confirm="confirmDelete"
      @cancel="cancelDelete"
    />
    <ConfirmDialog
      :open="Boolean(itemDeleteTarget)"
      title="删除比赛项目"
      :message="itemDeleteMessage"
      confirm-text="删除"
      danger
      :loading="itemDeleting"
      :error="itemDeleteError"
      @confirm="confirmDeleteItem"
      @cancel="cancelDeleteItem"
    />
  </div>
</template>

<style scoped>
/* 赛事列表：点整行都能选中；赛事名称是按钮，键盘也能选中 */
.event-row {
  cursor: pointer;
}

.check-cell {
  width: 36px;
  text-align: center;
}

.event-name {
  padding: 0;
  border: 0;
  background: none;
  color: inherit;
  font: inherit;
  text-align: left;
  cursor: pointer;
}

/* 两列表单里跨两列的字段（落在 FormField 的根元素上） */
.span-2 {
  grid-column: 1 / -1;
}

/* 「已报」一列：人数与「已满」标签并排，整体靠右 */
.num-cell {
  display: inline-flex;
  align-items: center;
  justify-content: flex-end;
  gap: 6px;
}
</style>
