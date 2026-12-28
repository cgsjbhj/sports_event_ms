<script setup>
// 公告管理（原型 admin_notices.html，F-20）：左侧是公告列表（含草稿），右侧是「发布公告 / 编辑公告」的编辑区。
// 公告有「保存草稿」「发布」两种保存，没有单独的发布接口：把状态存成已发布就是发布，发布时间由服务端记下；
// 已发布的公告保存后仍是已发布、发布时间不变。所选公告记在地址的 notice 参数里（后台首页的「最新公告」带着它跳过来）。
import { computed, nextTick, onMounted, reactive, ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'

import { eventApi } from '@/api/event'
import { noticeApi } from '@/api/notice'
import BaseTag from '@/components/base_tag.vue'
import ConfirmDialog from '@/components/confirm_dialog.vue'
import FormField from '@/components/form_field.vue'
import Icon from '@/components/base_icon.vue'
import NoticeStatusTag from '@/components/notice_status_tag.vue'
import { toast } from '@/components/toast'
import { fetchAll } from '@/utils/fetch_all'
import { focusFirstInvalid, splitApiError } from '@/utils/form_errors'
import { formatCount, formatDateTime, formatMonthDay } from '@/utils/format'
import { rules, validateFields } from '@/utils/validators'

const DRAFT = '草稿'
const PUBLISHED = '已发布'
// 赛事下拉一次取完：接口的每页上限是 100
const EVENT_PAGE_SIZE = 100
// 表单字段名与接口字段名一致，400 的提示才能放回对应字段的下方
const FIELDS = ['title', 'event_id', 'content']
const EMPTY_FORM = { title: '', event: '', is_top: false, content: '' }

const route = useRoute()
const router = useRouter()

// ── 公告列表 ──
const notices = ref([])
const loadingNotices = ref(false)
const noticesError = ref('')
// 请求序号：重载列表时只采用最后一次请求的结果
let listRequest = 0

// ── 所选公告（右侧编辑区对应的公告）──
const selectedId = ref(Number(route.query.notice) || null)
// 编辑区：editingId 为 null 表示正在新建；editingData 是表单所编辑公告的最新数据，点「重置」时用
const editingId = ref(null)
const editingData = ref(null)
const detailLoading = ref(false)
const detailError = ref('')
// 请求序号：快速切换公告时只采用最后一次请求的结果
let detailRequest = 0
// 刚保存的那条公告：即使它不在取回的列表里也保持选中
let keepSelectionId = null
// 点了「发布公告」正在写新的：此时列表重载不自动改选，免得把写了一半的表单切走
let composing = false

// ── 赛事下拉 ──
const events = ref([])

// ── 删除 ──
const deleteTarget = ref(null)
const deleting = ref(false)
const deleteError = ref('')

const isEdit = computed(() => editingId.value !== null)
const isPublished = computed(() => editingData.value?.status === PUBLISHED)
const formTitle = computed(() => (isEdit.value ? '编辑公告' : '发布公告'))
const listSummary = computed(() => {
  const top = notices.value.filter((notice) => notice.is_top === 1 && notice.status === PUBLISHED)
  const drafts = notices.value.filter((notice) => notice.status === DRAFT)
  let text = `共 ${formatCount(notices.value.length)} 条 · 置顶 ${formatCount(top.length)} 条`
  if (drafts.length) text += ` · 草稿 ${formatCount(drafts.length)} 条`
  return text
})
// 正在编辑的公告所关联的赛事不在前 100 场里时，用它的编号与名称补一个选项，保证下拉有选中项
const eventOptions = computed(() => {
  const current = editingData.value
  if (!current?.event_id || events.value.some((event) => event.id === current.event_id)) {
    return events.value
  }
  return [{ id: current.event_id, name: current.event_name }, ...events.value]
})
const deleteMessage = computed(() => {
  const notice = deleteTarget.value
  return notice ? `确定删除公告「${notice.title}」？删除后不可恢复。` : ''
})

// 与后端 NoticeWriteSerializer 的校验一致
const FIELD_RULES = {
  title: [rules.required('公告标题'), rules.maxLength(100, '公告标题')],
  content: [rules.required('公告内容'), rules.maxLength(5000, '公告内容')],
}

// ── 编辑区表单 ──
const formRef = ref(null)
const form = reactive({ ...EMPTY_FORM })
const errors = reactive(Object.fromEntries(FIELDS.map((field) => [field, ''])))
const formErrors = ref([])
const saving = ref(false)

function clearErrors() {
  for (const field of FIELDS) errors[field] = ''
  formErrors.value = []
}

function fillForm(source) {
  Object.assign(form, {
    title: source.title ?? '',
    event: source.event_id ?? '',
    is_top: source.is_top === 1,
    content: source.content ?? '',
  })
}

/** 让表单改为编辑 notice；传 null 表示新建 */
function setEditing(notice) {
  editingId.value = notice?.id ?? null
  editingData.value = notice ?? null
  clearErrors()
  if (notice) fillForm(notice)
  else Object.assign(form, EMPTY_FORM)
}

/** 把选中的公告写进地址，刷新或回到本页时还能恢复 */
function syncRoute() {
  const query = { ...route.query }
  if (selectedId.value) query.notice = String(selectedId.value)
  else delete query.notice
  router.replace({ query })
}

/** 清空编辑区并作废还在路上的详情请求（如所选公告刚被删除、或切到了新建） */
function clearDetail() {
  detailRequest += 1
  detailLoading.value = false
  detailError.value = ''
}

async function loadDetail() {
  const id = selectedId.value
  const request = ++detailRequest
  if (!id) return
  detailLoading.value = true
  detailError.value = ''
  try {
    const { data } = await noticeApi.detail(id)
    // 期间切换了所选公告：丢弃这次过期的响应
    if (request !== detailRequest) return
    editingId.value = data.id
    editingData.value = data
    clearErrors()
    fillForm(data)
  } catch (error) {
    if (request !== detailRequest) return
    editingId.value = null
    editingData.value = null
    detailError.value = error.message
  } finally {
    if (request === detailRequest) detailLoading.value = false
  }
}

/** 选中一条公告，右侧编辑区随之切换 */
function selectNotice(notice) {
  composing = false
  selectedId.value = notice.id
  syncRoute()
  loadDetail()
}

/** 页头与空状态里的「发布公告」：表单切到新建，并把焦点移过去 */
async function startCreate() {
  composing = true
  selectedId.value = null
  clearDetail()
  setEditing(null)
  syncRoute()
  await nextTick()
  formRef.value?.querySelector('[data-autofocus]')?.focus()
}

/** 列表取回后核对所选公告：保持选中，或改选第一条 */
async function reconcileSelection() {
  const current = notices.value.find((notice) => notice.id === selectedId.value)
  if (current) {
    // 进页面时详情已经在取，不重复请求
    if (detailLoading.value) return
    // 选中的公告已在编辑区里：保持不动（刚保存的已按接口返回的详情回填）
    if (editingId.value === current.id) return
    await loadDetail()
  } else if (selectedId.value && selectedId.value === keepSelectionId) {
    // 刚保存的公告不在列表里：保持选中
  } else if (!composing) {
    // 没有选中的公告，或它已不在列表里（被删除）：改选第一条；没有公告时回到新建
    clearDetail()
    selectedId.value = notices.value[0]?.id ?? null
    syncRoute()
    if (selectedId.value) await loadDetail()
    else setEditing(null)
  }
}

async function loadNotices() {
  const request = ++listRequest
  loadingNotices.value = true
  noticesError.value = ''
  try {
    const rows = await fetchAll((params) => noticeApi.list({ ...params, scope: 'all' }))
    // 期间又重载过：丢弃这次过期的响应
    if (request !== listRequest) return
    notices.value = rows
    await reconcileSelection()
  } catch (error) {
    if (request !== listRequest) return
    notices.value = []
    noticesError.value = error.message
    // 列表取不到时，地址里指定的公告仍按编号取详情
    if (selectedId.value && !detailLoading.value && editingId.value !== selectedId.value) {
      await loadDetail()
    }
  } finally {
    if (request === listRequest) loadingNotices.value = false
  }
}

async function loadEvents() {
  try {
    const { data } = await eventApi.list({ page_size: EVENT_PAGE_SIZE })
    events.value = data.results
  } catch (error) {
    // 赛事取不到时公告仍可保存，只是不能关联赛事（已关联的那场用公告自带的信息补上）
    events.value = []
    toast.error(`赛事列表加载失败：${error.message}`)
  }
}

function resetForm() {
  clearErrors()
  if (editingData.value) fillForm(editingData.value)
  else Object.assign(form, EMPTY_FORM)
}

/**
 * 保存。status 传「已发布」是发布，传「草稿」是保存草稿；已发布的公告保存时仍传「已发布」，
 * 服务端据此保持它的发布时间不变。
 */
async function submit(status) {
  clearErrors()
  const values = { title: form.title.trim(), content: form.content }
  const found = validateFields(values, FIELD_RULES)
  if (Object.keys(found).length) {
    Object.assign(errors, found)
    focusFirstInvalid(formRef)
    return
  }
  const payload = {
    title: values.title,
    content: values.content,
    event_id: form.event || null,
    is_top: form.is_top,
    status,
  }
  const id = editingId.value
  const creating = id === null
  // 这次保存算不算「发布」：新建即发布，或把草稿发布出去
  const publishing = status === PUBLISHED && editingData.value?.status !== PUBLISHED
  saving.value = true
  keepSelectionId = null
  try {
    const { data } = await (creating ? noticeApi.create(payload) : noticeApi.update(id, payload))
    if (publishing) toast.success('公告已发布，各角色在首页即可看到')
    else if (creating) toast.success('已保存为草稿，发布后才对外显示')
    else toast.success('修改成功')
    composing = false
    // 以接口返回的为准回填表单，并选中新保存的这条
    selectedId.value = data.id
    editingId.value = data.id
    editingData.value = data
    clearErrors()
    fillForm(data)
    syncRoute()
    keepSelectionId = data.id
    await loadNotices()
  } catch (error) {
    // 400：字段校验；其他错误（如公告已被删除）的提示显示在表单上方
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
    const { message } = await noticeApi.remove(target.id)
    deleteTarget.value = null
    toast.success(message || '删除成功')
    // 删掉的正是所选与正在编辑的公告：编辑区回到新建，列表重新载入后改选第一条
    if (selectedId.value === target.id) {
      composing = false
      selectedId.value = null
      clearDetail()
      setEditing(null)
      syncRoute()
    }
    await loadNotices()
  } catch (error) {
    // 网络错误的提示已由请求封装统一给出；其余错误显示在对话框里
    if (!error.network) deleteError.value = error.message
  } finally {
    deleting.value = false
  }
}

onMounted(() => {
  loadEvents()
  loadNotices()
  // 地址里带着所选公告时先单独取详情，编辑区不必等列表返回
  if (selectedId.value) loadDetail()
})
</script>

<template>
  <div>
    <div class="page-head">
      <div>
        <h1>公告管理</h1>
        <p>发布赛事通知、赛程变更等公告</p>
      </div>
      <div class="page-actions">
        <button type="button" class="btn btn-primary" @click="startCreate">
          <Icon name="send" small />发布公告
        </button>
      </div>
    </div>

    <div class="grid">
      <section class="card col-4">
        <div class="card-head">
          <div>
            <div class="card-title">公告列表</div>
            <div class="card-sub">{{ notices.length ? listSummary : '' }}</div>
          </div>
          <div></div>
        </div>

        <div v-if="loadingNotices && !notices.length" class="state" role="status">
          <span class="spinner" aria-hidden="true"></span>加载中…
        </div>
        <div v-else-if="noticesError" class="state">
          <Icon name="refresh" />
          <div class="state-title">加载失败</div>
          <p>{{ noticesError }}</p>
          <button type="button" class="btn" @click="loadNotices">重试</button>
        </div>
        <div v-else-if="!notices.length" class="state">
          <Icon name="megaphone" />
          <div class="state-title">还没有公告</div>
          <p>点右上角的「发布公告」发布第一条公告。</p>
        </div>
        <!-- 顺序就是接口给的顺序：已发布的在前，其中置顶的在前，草稿排在最后 -->
        <ul v-else class="list notice-list" :aria-busy="loadingNotices">
          <li v-for="notice in notices" :key="notice.id" :class="{ on: notice.id === selectedId }">
            <button
              type="button"
              class="notice-item"
              :aria-current="notice.id === selectedId ? 'true' : undefined"
              @click="selectNotice(notice)"
            >
              <span class="notice-title">{{ notice.title }}</span>
              <span class="small muted notice-date">
                {{ notice.status === PUBLISHED ? formatMonthDay(notice.published_at) : '未发布' }}
              </span>
            </button>
            <span class="row notice-tags">
              <BaseTag v-if="notice.is_top === 1" label="置顶" variant="brand" />
              <NoticeStatusTag :status="notice.status" />
            </span>
          </li>
        </ul>
      </section>

      <section class="card col-8">
        <div class="card-head">
          <div><div class="card-title">{{ formTitle }}</div></div>
          <span v-if="detailLoading" class="row small muted" role="status">
            <span class="spinner spinner-sm" aria-hidden="true"></span>加载中…
          </span>
          <div v-else></div>
        </div>

        <div v-if="detailLoading" class="state" role="status">
          <span class="spinner" aria-hidden="true"></span>加载中…
        </div>
        <div v-else-if="detailError" class="state">
          <Icon name="refresh" />
          <div class="state-title">公告加载失败</div>
          <p>{{ detailError }}</p>
          <button type="button" class="btn" @click="loadDetail">重试</button>
        </div>
        <!-- 表单的提交按钮是「保存」（已发布）或「保存草稿」：在标题框按回车不会把公告发出去 -->
        <form
          v-else
          ref="formRef"
          class="card-body"
          novalidate
          @submit.prevent="submit(isPublished ? PUBLISHED : DRAFT)"
        >
          <div v-if="formErrors.length" class="form-alert" role="alert">
            <ul><li v-for="message in formErrors" :key="message">{{ message }}</li></ul>
          </div>
          <div class="form-grid">
            <FormField label="公告标题" required :error="errors.title">
              <template #default="{ control }">
                <input
                  v-bind="control"
                  v-model="form.title"
                  class="input"
                  type="text"
                  maxlength="100"
                  data-autofocus
                />
              </template>
            </FormField>
            <FormField label="关联赛事" :error="errors.event_id" hint="选填；不关联时不限定赛事">
              <template #default="{ control }">
                <select v-bind="control" v-model="form.event" class="select">
                  <option value="">不关联</option>
                  <option v-for="event in eventOptions" :key="event.id" :value="event.id">
                    {{ event.name }}
                  </option>
                </select>
              </template>
            </FormField>
            <div class="field">
              <label class="check"><input v-model="form.is_top" type="checkbox" />置顶显示</label>
              <p class="field-hint">置顶的公告排在各首页公告列表的最前面</p>
            </div>
            <FormField
              class="span-2"
              label="公告内容"
              required
              :error="errors.content"
              hint="纯文本，保留换行；最多 5000 字"
            >
              <template #default="{ control }">
                <textarea
                  v-bind="control"
                  v-model="form.content"
                  class="input editor"
                  maxlength="5000"
                ></textarea>
              </template>
            </FormField>
          </div>
          <p class="small muted mt12">
            <template v-if="isPublished">
              已发布的公告保存后仍是已发布，发布时间不变；不想再展示就删除。
            </template>
            <template v-else>保存草稿只有管理员能看到；发布后各角色在首页即可看到。</template>
          </p>
          <div class="between mt16">
            <span class="row">
              <button
                v-if="isEdit"
                type="button"
                class="btn btn-danger"
                :disabled="saving"
                @click="askDelete"
              >
                <Icon name="x" small />删除
              </button>
              <span v-else></span>
              <!-- 编辑区只在取到详情后显示，这里 editingData 一定有值 -->
              <span v-if="isEdit" class="row small muted notice-meta">
                <span>
                  最后修改：{{ formatDateTime(editingData.updated_at) }} · {{ editingData.publisher_name }}
                </span>
                <span v-if="isPublished">发布于 {{ formatDateTime(editingData.published_at) }}</span>
              </span>
            </span>
            <span class="row">
              <button type="button" class="btn" :disabled="saving" @click="resetForm">重置</button>
              <template v-if="isPublished">
                <button type="submit" class="btn btn-primary" :disabled="saving">
                  <Icon name="check" small />{{ saving ? '保存中…' : '保存' }}
                </button>
              </template>
              <template v-else>
                <button type="submit" class="btn" :disabled="saving">
                  {{ saving ? '保存中…' : '保存草稿' }}
                </button>
                <button
                  type="button"
                  class="btn btn-primary"
                  :disabled="saving"
                  @click="submit(PUBLISHED)"
                >
                  <Icon name="send" small />发布
                </button>
              </template>
            </span>
          </div>
        </form>
      </section>
    </div>

    <ConfirmDialog
      :open="Boolean(deleteTarget)"
      title="删除公告"
      :message="deleteMessage"
      confirm-text="删除"
      danger
      :loading="deleting"
      :error="deleteError"
      @confirm="confirmDelete"
      @cancel="cancelDelete"
    />
  </div>
</template>

<style scoped>
/* 原型样式表里没有的结构样式：只用已有的令牌，不新增颜色值 */

/* 两列表单里跨两列的字段（落在 FormField 的根元素上） */
.span-2 {
  grid-column: 1 / -1;
}

/* 公告多时在卡片内滚动 */
.notice-list {
  max-height: 560px;
  overflow: auto;
}

/* 标题是按钮：点标题就能选中，键盘也能选中 */
.notice-item {
  display: flex;
  flex: 1;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  min-width: 0;
  padding: 0;
  border: 0;
  background: none;
  color: inherit;
  font: inherit;
  text-align: left;
  cursor: pointer;
}

.notice-item:hover .notice-title {
  color: var(--brand-text);
}

/* 当前项：原型 .list li a.on 的做法，文字用品牌色并加粗 */
li.on .notice-title {
  color: var(--brand-text);
  font-weight: 600;
}

.notice-title {
  overflow-wrap: anywhere;
}

.notice-date,
.notice-tags {
  flex: none;
}

.notice-date {
  font-variant-numeric: tabular-nums;
}

/* 「最后修改」与「发布于」上下两行 */
.notice-meta {
  flex-direction: column;
  align-items: flex-start;
  gap: 0;
}
</style>
