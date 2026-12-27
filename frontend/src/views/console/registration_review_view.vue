<script setup>
// 报名审核（原型 admin_registrations.html）：按赛事、项目、状态、关键字筛选报名，逐条通过或驳回（F-10）；导出报名表（F-22）。
// 地址里的 status、event_id 是预设筛选（首页的待办会带着过来）；查询后把生效的条件写回地址，刷新后还是这个条件。
import { computed, onMounted, reactive, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'

import BasePagination from '@/components/base_pagination.vue'
import BaseTag from '@/components/base_tag.vue'
import Icon from '@/components/base_icon.vue'
import RegistrationDetailDialog from '@/components/registration_detail_dialog.vue'
import RegistrationReviewDialog from '@/components/registration_review_dialog.vue'
import UserAvatar from '@/components/user_avatar.vue'
import { toast } from '@/components/toast'
import { exportRegistrations, saveBlob } from '@/api/export'
import { eventApi } from '@/api/event'
import { registrationApi } from '@/api/registration'
import { useAuthStore } from '@/stores/auth_store'
import { formatCount, formatDateTime } from '@/utils/format'
import { PERMISSION } from '@/utils/permissions'

const PAGE_SIZE = 10
// 赛事下拉一次取完：接口的每页上限是 100
const EVENT_PAGE_SIZE = 100
const PENDING = '待审核'
// 状态筛选的选项即方案 4.3 节的报名状态；地址里 status=all 表示「全部状态」
const STATUS_OPTIONS = [PENDING, '已通过', '已驳回']
const ALL = 'all'
// 报名状态的标签配色（原型：待审核黄、已通过绿、已驳回红）
const STATUS_TAG = { 待审核: 'warn', 已通过: 'good', 已驳回: 'crit' }

const route = useRoute()
const router = useRouter()
const auth = useAuthStore()
const canExport = computed(() => auth.hasPermission(PERMISSION.EXPORT_DATA))

/** 地址里预设的状态：all 表示全部状态；没有给出或不是合法状态时，默认看待审核的 */
function presetStatus() {
  const value = String(route.query.status ?? '')
  if (value === ALL) return ''
  return STATUS_OPTIONS.includes(value) ? value : PENDING
}

const filters = reactive({
  event_id: Number(route.query.event_id) || '',
  item_id: '',
  status: presetStatus(),
  keyword: '',
})
// 点「查询」后才生效的条件，避免输入时列表反复刷新
const applied = reactive({ ...filters })

const page = ref(1)
const list = ref([])
const count = ref(0)
const loading = ref(false)
const loadError = ref('')
// 同一赛事范围内待审核的条数（不分项目、关键字）；null 表示还没取到
const pendingCount = ref(null)
const exporting = ref(false)

const events = ref([])
// 地址里预设的赛事不在下拉的前 100 场里时，用它的详情补一个选项，保证下拉框有选中项
const extraEvent = ref(null)
const eventOptions = computed(() =>
  extraEvent.value && !events.value.some((event) => event.id === extraEvent.value.id)
    ? [extraEvent.value, ...events.value]
    : events.value,
)
const itemOptions = ref([])

// 正在审核的报名与审核方式；detailTarget 是要查看详情的已审核报名
const reviewTarget = ref(null)
const reviewApproved = ref(true)
const detailTarget = ref(null)

const hasFilter = computed(
  () => Boolean(applied.event_id || applied.item_id || applied.status || applied.keyword),
)

// 请求序号：快速切换条件时只采用最后一次请求的结果
let listRequest = 0
let itemsRequest = 0
let pendingRequest = 0

function listParams() {
  const params = { page: page.value, page_size: PAGE_SIZE }
  if (applied.event_id) params.event_id = applied.event_id
  if (applied.item_id) params.item_id = applied.item_id
  if (applied.status) params.status = applied.status
  if (applied.keyword) params.keyword = applied.keyword
  return params
}

async function load() {
  const request = ++listRequest
  loading.value = true
  loadError.value = ''
  try {
    const { data } = await registrationApi.list(listParams())
    // 期间又查询过：丢弃这次过期的响应
    if (request !== listRequest) return
    list.value = data.results
    count.value = data.count
  } catch (error) {
    if (request !== listRequest) return
    // 审核后待审核的条数变少，当前页可能已经不存在：回到第一页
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

/** 待审核的条数：与列表同赛事范围，不分项目、关键字。取不到时显示「—」 */
async function loadPendingCount() {
  const request = ++pendingRequest
  const params = { status: PENDING, page_size: 1 }
  if (applied.event_id) params.event_id = applied.event_id
  try {
    const { data } = await registrationApi.list(params)
    // 期间又查询过：丢弃这次过期的响应
    if (request !== pendingRequest) return
    pendingCount.value = data.count
  } catch {
    if (request !== pendingRequest) return
    pendingCount.value = null
  }
}

function refresh() {
  load()
  loadPendingCount()
}

/** 赛事下拉的选项：一次取完前 100 场 */
async function loadEvents() {
  try {
    const { data } = await eventApi.list({ page_size: EVENT_PAGE_SIZE })
    events.value = data.results
  } catch (error) {
    // 赛事取不到时列表仍可按状态、关键字浏览；导出需要先选赛事，到时再提示
    toast.error(`赛事列表加载失败：${error.message}`)
  }
}

/** 筛选框里的赛事变了：项目下拉换成新赛事的项目，已选的项目作废 */
async function onEventChange() {
  const eventId = filters.event_id
  const request = ++itemsRequest
  filters.item_id = ''
  itemOptions.value = []
  if (!eventId) return
  try {
    const { data } = await eventApi.detail(eventId)
    if (request !== itemsRequest) return
    itemOptions.value = data.items
    extraEvent.value = { id: data.id, name: data.name }
  } catch (error) {
    if (request !== itemsRequest) return
    // 项目取不到时下拉为空，列表仍可按赛事筛选
    toast.error(`比赛项目加载失败：${error.message}`)
  }
}

watch(
  () => filters.event_id,
  () => onEventChange(),
)

/** 把生效的条件写回地址（不产生历史记录） */
function syncRoute() {
  const query = { ...route.query }
  if (applied.event_id) query.event_id = String(applied.event_id)
  else delete query.event_id
  query.status = applied.status || ALL
  router.replace({ query })
}

function search() {
  Object.assign(applied, {
    event_id: filters.event_id,
    item_id: filters.item_id,
    status: filters.status,
    keyword: filters.keyword.trim(),
  })
  page.value = 1
  refresh()
  syncRoute()
}

// 清除筛选回到默认：全部赛事、全部项目、待审核
function resetFilters() {
  Object.assign(filters, { event_id: '', item_id: '', status: PENDING, keyword: '' })
  search()
}

function changePage(next) {
  page.value = next
  load()
}

/** 导出生效的筛选条件下的报名表；接口要求先选定赛事 */
async function exportList() {
  if (!applied.event_id) {
    toast.info('请先选择赛事，再导出报名表')
    return
  }
  exporting.value = true
  try {
    const params = { event_id: applied.event_id }
    if (applied.item_id) params.item_id = applied.item_id
    if (applied.status) params.status = applied.status
    const { blob, fileName } = await exportRegistrations(params)
    saveBlob(blob, fileName)
    toast.success('报名表已导出')
  } catch (error) {
    // 网络错误的提示已由请求封装统一给出；404：所选赛事已不存在
    if (!error.network) toast.error(error.message)
  } finally {
    exporting.value = false
  }
}

function askApprove(row) {
  reviewApproved.value = true
  reviewTarget.value = row
}

function askReject(row) {
  reviewApproved.value = false
  reviewTarget.value = row
}

/** 审核流程结束（成功，或这条报名已被别人审核过）：关掉对话框，按最新数据刷新 */
function onReviewed() {
  reviewTarget.value = null
  refresh()
}

onMounted(() => {
  loadEvents()
  onEventChange()
  refresh()
})
</script>

<template>
  <div>
    <div class="page-head">
      <div>
        <h1>报名审核</h1>
        <p>审核通过的运动员方可编入赛程</p>
      </div>
      <div v-if="canExport" class="page-actions">
        <button type="button" class="btn" :disabled="exporting" @click="exportList">
          <Icon name="download" small />{{ exporting ? '导出中…' : '导出报名表' }}
        </button>
      </div>
    </div>

    <form class="filters" @submit.prevent="search">
      <div class="filter-item">
        <label for="filter-event">赛事</label>
        <select id="filter-event" v-model="filters.event_id" class="select">
          <option value="">全部赛事</option>
          <option v-for="event in eventOptions" :key="event.id" :value="event.id">{{ event.name }}</option>
        </select>
      </div>
      <div class="filter-item">
        <label for="filter-item">项目</label>
        <select id="filter-item" v-model="filters.item_id" class="select" :disabled="!filters.event_id">
          <option value="">全部项目</option>
          <option v-for="item in itemOptions" :key="item.id" :value="item.id">
            {{ item.name }}（{{ item.group_name }}）
          </option>
        </select>
      </div>
      <div class="filter-item">
        <label for="filter-status">状态</label>
        <select id="filter-status" v-model="filters.status" class="select">
          <option value="">全部状态</option>
          <option v-for="status in STATUS_OPTIONS" :key="status" :value="status">{{ status }}</option>
        </select>
      </div>
      <div class="filter-item">
        <label for="filter-keyword">关键词</label>
        <input
          id="filter-keyword"
          v-model="filters.keyword"
          class="input"
          type="search"
          maxlength="50"
          placeholder="姓名 / 学号 / 报名编号"
        />
      </div>
      <div><button type="submit" class="btn btn-primary btn-sm"><Icon name="search" small />查询</button></div>
    </form>

    <section class="card">
      <div class="card-head">
        <div><div class="card-title">报名列表</div></div>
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
        <div class="state-title">加载失败</div>
        <p>{{ loadError }}</p>
        <!-- 列表与待审核数一起重来，否则待审核数会一直停在「—」 -->
        <button type="button" class="btn" @click="refresh">重试</button>
      </div>
      <div v-else-if="!list.length" class="state">
        <Icon name="clipboard" />
        <div class="state-title">{{ hasFilter ? '没有符合条件的报名' : '暂无报名' }}</div>
        <p>{{ hasFilter ? '换个条件再查询，或清除筛选。' : '运动员提交报名后会显示在这里。' }}</p>
        <button v-if="hasFilter" type="button" class="btn" @click="resetFilters">清除筛选</button>
      </div>
      <div v-else class="table-wrap" :aria-busy="loading">
        <table class="tbl">
          <thead>
            <tr>
              <th scope="col">报名编号</th>
              <th scope="col">姓名 / 单位</th>
              <th scope="col">赛事</th>
              <th scope="col">项目</th>
              <th scope="col">提交时间</th>
              <th scope="col">状态</th>
              <th scope="col">审核意见</th>
              <th scope="col">操作</th>
            </tr>
          </thead>
          <tbody>
            <tr v-for="row in list" :key="row.id">
              <td>{{ row.reg_no }}</td>
              <td>
                <span class="row">
                  <UserAvatar :name="row.user.real_name" />
                  <span>
                    <span class="strong">{{ row.user.real_name }}</span><br>
                    <!-- 报名时填写的单位；没有填写时取账号上的单位 -->
                    <span class="small muted">{{ row.unit || row.user.unit || '—' }}</span>
                  </span>
                </span>
              </td>
              <td>{{ row.event_name }}</td>
              <td>{{ row.item_name }}</td>
              <td>{{ formatDateTime(row.submitted_at) }}</td>
              <td><BaseTag :label="row.status" :variant="STATUS_TAG[row.status] ?? ''" /></td>
              <td class="remark">{{ row.review_remark || '—' }}</td>
              <td>
                <span class="ops">
                  <template v-if="row.status === PENDING">
                    <button type="button" class="btn btn-link btn-sm" @click="askApprove(row)">通过</button>
                    <button type="button" class="btn btn-link btn-sm danger" @click="askReject(row)">驳回</button>
                  </template>
                  <button v-else type="button" class="btn btn-link btn-sm" @click="detailTarget = row">查看</button>
                </span>
              </td>
            </tr>
          </tbody>
        </table>
      </div>

      <div v-if="!loading && !loadError" class="pager">
        <span>
          共 {{ formatCount(count) }} 条，其中待审核
          {{ pendingCount === null ? '—' : formatCount(pendingCount) }} 条
        </span>
        <BasePagination :page="page" :page-size="PAGE_SIZE" :total="count" @change="changePage" />
      </div>
    </section>

    <RegistrationReviewDialog
      :open="Boolean(reviewTarget)"
      :registration="reviewTarget"
      :approved="reviewApproved"
      @close="reviewTarget = null"
      @done="onReviewed"
    />
    <RegistrationDetailDialog
      :open="Boolean(detailTarget)"
      :registration="detailTarget"
      @close="detailTarget = null"
    />
  </div>
</template>

<style scoped>
/* 还没选赛事时项目下拉不可用 */
.select:disabled {
  opacity: 0.5;
  cursor: not-allowed;
}

/* 审核意见可能很长：限制这一列的宽度，允许换行 */
.remark {
  max-width: 240px;
  overflow-wrap: anywhere;
}
</style>
