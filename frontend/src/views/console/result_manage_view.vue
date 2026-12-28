<script setup>
// 成绩管理（原型 admin_results.html，F-17、F-19）：各场赛程的成绩状态，发布、撤回、查看与导出。
// 裁判提交的成绩是「待发布」，管理员确认后发布，运动员与观众才能查询；
// 已发布的成绩要更正，先撤回（名次与得分清空），由裁判重新录入并提交。
// 筛选条件记在地址栏的 event、item、status 参数里。
import { computed, onMounted, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'

import { exportResults } from '@/api/export'
import { resultApi } from '@/api/result'
import { scheduleApi } from '@/api/schedule'
import AdminResultSheetDialog from '@/components/admin_result_sheet_dialog.vue'
import Icon from '@/components/base_icon.vue'
import BasePagination from '@/components/base_pagination.vue'
import ConfirmDialog from '@/components/confirm_dialog.vue'
import ResultStatusTag from '@/components/result_status_tag.vue'
import { toast } from '@/components/toast'
import { useAuthStore } from '@/stores/auth_store'
import { useEventOptions } from '@/utils/event_options'
import { formatClock, formatCount, formatDate } from '@/utils/format'
import { PERMISSION } from '@/utils/permissions'
import { RESULT_STATUS_OPTIONS } from '@/utils/status_labels'
import { useExport } from '@/utils/use_export'

const PAGE_SIZE = 10

const route = useRoute()
const router = useRouter()
const auth = useAuthStore()
const canExport = computed(() => auth.hasPermission(PERMISSION.EXPORT_DATA))
const { exporting, runExport } = useExport()

// ---- 筛选条件：都记在地址栏里 ----
const selectedEventId = computed(() => Number(route.query.event) || 0)
const selectedItemId = computed(() => Number(route.query.item) || 0)
const selectedStatus = computed(() => String(route.query.status || ''))

function updateQuery(patch) {
  return router.replace({ query: { ...route.query, ...patch } })
}

const eventChoice = computed({
  get: () => selectedEventId.value || '',
  // 换了赛事，项目的筛选随之作废
  set: (id) => updateQuery({ event: id || undefined, item: undefined }),
})
const itemChoice = computed({
  get: () => selectedItemId.value || '',
  set: (id) => updateQuery({ item: id || undefined }),
})
const statusChoice = computed({
  get: () => selectedStatus.value || '',
  set: (status) => updateQuery({ status: status || undefined }),
})

const { eventOptions, itemOptions, loaded } = useEventOptions(() => selectedEventId.value)

// 没有指定赛事时看第一场
watch(eventOptions, (options) => {
  if (!selectedEventId.value && options.length) eventChoice.value = options[0].id
})

// ---- 成绩列表：所选赛事的全部赛程（含未发布的）及其成绩状态 ----
const list = ref([])
const count = ref(0)
const page = ref(1)
const loading = ref(false)
const loadError = ref('')
// 同一赛事、同一项目范围里待发布的场数（不分状态）；null 表示还没取到
const pendingCount = ref(null)
// 要查看录入表的赛程
const sheetTarget = ref(null)
// 请求序号：快速切换条件时只采用最后一次请求的结果
let listRequest = 0
let pendingRequest = 0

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
    if (selectedItemId.value) params.item_id = selectedItemId.value
    if (selectedStatus.value) params.result_status = selectedStatus.value
    const { data } = await scheduleApi.list(params)
    // 期间又切换过：丢弃这次过期的响应
    if (request !== listRequest) return
    list.value = data.results
    count.value = data.count
  } catch (error) {
    if (request !== listRequest) return
    // 场次变少后当前页可能已经不存在：回到第一页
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

/** 待发布的场数：与列表同赛事、同项目，不分状态 */
async function loadPendingCount() {
  const request = ++pendingRequest
  pendingCount.value = null
  if (!selectedEventId.value) return
  try {
    const params = {
      event_id: selectedEventId.value,
      scope: 'all',
      result_status: '待发布',
      page_size: 1,
    }
    if (selectedItemId.value) params.item_id = selectedItemId.value
    const { data } = await scheduleApi.list(params)
    if (request === pendingRequest) pendingCount.value = data.count
  } catch {
    if (request === pendingRequest) pendingCount.value = null
  }
}

function refresh() {
  load()
  loadPendingCount()
}

function changePage(next) {
  page.value = next
  load()
}

watch(
  () => [selectedEventId.value, selectedItemId.value, selectedStatus.value],
  () => {
    page.value = 1
    refresh()
  },
)

// ---- 发布、撤回：方案 7.5 节要求先确认 ----
const ACTION_TEXT = {
  publish: {
    title: '发布成绩',
    confirm: '发布',
    danger: false,
    message: (row) =>
      `发布后运动员与观众即可查询「${row.item_name} · ${row.round_label}」的成绩。确定发布？`,
  },
  revoke: {
    title: '撤回成绩',
    confirm: '撤回',
    danger: true,
    message: (row) =>
      `撤回后「${row.item_name} · ${row.round_label}」的名次与得分清空，由录入裁判重新录入并提交。确定撤回？`,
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
      await resultApi.publish(row.id)
      toast.success('成绩已发布')
    } else {
      await resultApi.revoke(row.id)
      toast.success('成绩已撤回，等裁判重新录入')
    }
    action.value = null
    refresh()
  } catch (error) {
    // 网络错误的提示已由请求封装统一给出；409：只有待发布的能发布、只有已发布的能撤回
    if (!error.network) actionError.value = error.message
  } finally {
    actionLoading.value = false
  }
}

/** 导出生效的筛选条件下的成绩表；不筛状态时导出已提交的（待发布与已发布） */
function exportList() {
  if (!selectedEventId.value) return
  const params = { event_id: selectedEventId.value }
  if (selectedItemId.value) params.item_id = selectedItemId.value
  if (selectedStatus.value) params.status = selectedStatus.value
  runExport(exportResults, params, '成绩表已导出')
}

onMounted(() => {
  refresh()
})
</script>

<template>
  <div>
    <div class="page-head">
      <div>
        <h1>成绩管理</h1>
        <p>确认发布裁判提交的成绩，导出成绩数据</p>
      </div>
      <div v-if="canExport" class="page-actions">
        <button type="button" class="btn" :disabled="exporting || !selectedEventId" @click="exportList">
          <Icon name="download" small />{{ exporting ? '导出中…' : '导出成绩表' }}
        </button>
      </div>
    </div>

    <!-- 三个下拉都是立即生效；拦住表单提交，免得按回车刷新页面 -->
    <form class="filters" @submit.prevent>
      <div class="filter-item">
        <label for="filter-event">赛事</label>
        <select id="filter-event" v-model="eventChoice" class="select">
          <option v-if="!eventOptions.length" value="">暂无赛事</option>
          <option v-for="event in eventOptions" :key="event.id" :value="event.id">{{ event.name }}</option>
        </select>
      </div>
      <div class="filter-item">
        <label for="filter-item">项目</label>
        <select id="filter-item" v-model="itemChoice" class="select" :disabled="!selectedEventId">
          <option value="">全部项目</option>
          <option v-for="item in itemOptions" :key="item.id" :value="item.id">
            {{ item.name }}（{{ item.group_name }}）
          </option>
        </select>
      </div>
      <div class="filter-item">
        <label for="filter-status">状态</label>
        <select id="filter-status" v-model="statusChoice" class="select">
          <option value="">全部状态</option>
          <option v-for="status in RESULT_STATUS_OPTIONS" :key="status" :value="status">{{ status }}</option>
        </select>
      </div>
    </form>

    <section v-if="!loaded" class="card">
      <div class="state" role="status">
        <span class="spinner" aria-hidden="true"></span>加载中…
      </div>
    </section>
    <section v-else-if="!selectedEventId" class="card">
      <div class="state">
        <Icon name="medal" />
        <div class="state-title">暂无赛事</div>
        <p>赛事发布并编排赛程后，可以在这里管理各场比赛的成绩。</p>
      </div>
    </section>

    <template v-else>
      <div class="alert mb12">
        <Icon name="medal" small />
        <span>发布后运动员与观众即可查询；已发布成绩如需更正，先撤回再由裁判重新录入。</span>
      </div>

      <section class="card">
        <div class="card-head">
          <div>
            <div class="card-title">成绩列表</div>
            <div class="card-sub">各场赛程的录入与发布情况</div>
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
          <div class="state-title">成绩列表加载失败</div>
          <p>{{ loadError }}</p>
          <button type="button" class="btn" @click="refresh">重试</button>
        </div>
        <div v-else-if="!list.length" class="state">
          <Icon name="medal" />
          <div class="state-title">{{ selectedStatus ? `没有「${selectedStatus}」的赛程` : '还没有赛程' }}</div>
          <p>{{ selectedStatus ? '换个状态看看。' : '先在「赛程编排」里编排并发布赛程。' }}</p>
        </div>
        <div v-else class="table-wrap" :aria-busy="loading">
          <table class="tbl">
            <thead>
              <tr>
                <th scope="col">赛程编号</th>
                <th scope="col">比赛时间</th>
                <th scope="col">比赛</th>
                <th scope="col">录入裁判</th>
                <th scope="col" class="num">已录 / 人数</th>
                <th scope="col">状态</th>
                <th scope="col">操作</th>
              </tr>
            </thead>
            <tbody>
              <tr v-for="row in list" :key="row.id">
                <td>{{ row.schedule_no }}</td>
                <td class="num">
                  {{ formatDate(row.start_time) }} {{ formatClock(row.start_time) }}–{{ formatClock(row.end_time) }}
                </td>
                <td>
                  <span class="strong">{{ row.item_name }}</span><br>
                  <span class="small muted">{{ row.group_name }} · {{ row.round_label }}</span>
                </td>
                <td>{{ row.judge_name || '—' }}</td>
                <td class="num">{{ row.entered_count }} / {{ row.participant_count }}</td>
                <td><ResultStatusTag :status="row.result_status" /></td>
                <td>
                  <span class="ops">
                    <template v-if="row.result_status === '待发布'">
                      <button type="button" class="btn btn-link btn-sm" @click="sheetTarget = row">预览</button>
                      <button
                        type="button"
                        class="btn btn-primary btn-sm"
                        @click="action = { kind: 'publish', row }"
                      >发布</button>
                    </template>
                    <template v-else-if="row.result_status === '已发布'">
                      <button type="button" class="btn btn-link btn-sm" @click="sheetTarget = row">查看</button>
                      <button
                        type="button"
                        class="btn btn-link btn-sm danger"
                        @click="action = { kind: 'revoke', row }"
                      >撤回</button>
                    </template>
                    <button
                      v-else-if="row.result_status === '录入中'"
                      type="button"
                      class="btn btn-link btn-sm"
                      @click="sheetTarget = row"
                    >查看进度</button>
                    <button
                      v-else-if="row.result_status === '已撤回'"
                      type="button"
                      class="btn btn-link btn-sm"
                      @click="sheetTarget = row"
                    >查看</button>
                    <span v-else class="small muted">尚未录入</span>
                  </span>
                </td>
              </tr>
            </tbody>
          </table>
        </div>

        <div v-if="!loading && !loadError" class="pager">
          <span>
            共 {{ formatCount(count) }} 场，其中待发布
            {{ pendingCount === null ? '—' : formatCount(pendingCount) }} 场
          </span>
          <BasePagination :page="page" :page-size="PAGE_SIZE" :total="count" @change="changePage" />
        </div>
      </section>
    </template>

    <AdminResultSheetDialog :open="Boolean(sheetTarget)" :schedule="sheetTarget" @close="sheetTarget = null" />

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
