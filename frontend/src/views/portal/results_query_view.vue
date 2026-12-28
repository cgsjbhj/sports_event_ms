<script setup>
// 成绩查询（原型 results_query.html，F-18）：按赛事、项目、轮次查询已发布的成绩与名次。
// 公开页面，观众也能查；登录的运动员另看自己的名次与成绩（需要 result.query_mine）。
// 名次按场次（赛程）各算一次：表里每个场次带一行分组标题，组内按名次排列。
// 所选赛事、项目、轮次记在地址栏的 event、item、round 参数里。
import { computed, onMounted, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'

import { resultApi } from '@/api/result'
import BasePagination from '@/components/base_pagination.vue'
import BaseTag from '@/components/base_tag.vue'
import Icon from '@/components/base_icon.vue'
import UserAvatar from '@/components/user_avatar.vue'
import { useAuthStore } from '@/stores/auth_store'
import { useEventOptions } from '@/utils/event_options'
import { fetchAll } from '@/utils/fetch_all'
import { formatCount, formatDateTime, formatScore } from '@/utils/format'
import { PERMISSION } from '@/utils/permissions'
import { REMARK_TAG, ROUND_OPTIONS } from '@/utils/status_labels'

const PAGE_SIZE = 20

const route = useRoute()
const router = useRouter()
const auth = useAuthStore()

// ---- 筛选条件：都记在地址栏里 ----
const selectedEventId = computed(() => Number(route.query.event) || 0)
const selectedItemId = computed(() => Number(route.query.item) || 0)
const selectedRound = computed(() => String(route.query.round ?? ''))

function updateQuery(patch) {
  return router.replace({ query: { ...route.query, ...patch } })
}

const eventChoice = computed({
  get: () => selectedEventId.value || '',
  // 换了赛事，项目与轮次随之作废
  set: (id) => updateQuery({ event: id || undefined, item: undefined, round: undefined }),
})
const itemChoice = computed({
  get: () => selectedItemId.value || '',
  set: (id) => updateQuery({ item: id || undefined }),
})
const roundChoice = computed({
  get: () => selectedRound.value,
  set: (round) => updateQuery({ round: round || undefined }),
})

const { events, eventOptions, itemOptions, loaded } = useEventOptions(() => selectedEventId.value)

// 没有指定赛事时看第一场；指定了赛事但没有项目时看它的第一个项目
watch(eventOptions, (options) => {
  if (!selectedEventId.value && options.length) eventChoice.value = options[0].id
})
watch(itemOptions, (items) => {
  if (selectedEventId.value && !selectedItemId.value && items.length) {
    itemChoice.value = items[0].id
  }
})

const selectedEvent = computed(() =>
  eventOptions.value.find((event) => event.id === selectedEventId.value),
)
const selectedItem = computed(() => itemOptions.value.find((item) => item.id === selectedItemId.value))

// ---- 成绩列表 ----
const rows = ref([])
const count = ref(0)
const page = ref(1)
const loading = ref(false)
const loadError = ref('')
// 请求序号：快速切换条件时只采用最后一次请求的结果
let listRequest = 0

async function load() {
  if (!selectedEventId.value || !selectedItemId.value) return
  const request = ++listRequest
  loading.value = true
  loadError.value = ''
  try {
    const params = {
      event_id: selectedEventId.value,
      item_id: selectedItemId.value,
      page: page.value,
      page_size: PAGE_SIZE,
    }
    if (selectedRound.value) params.round = selectedRound.value
    const { data } = await resultApi.list(params)
    // 期间又切换过：丢弃这次过期的响应
    if (request !== listRequest) return
    rows.value = data.results
    count.value = data.count
  } catch (error) {
    if (request !== listRequest) return
    // 条件变化后当前页可能已经不存在：回到第一页
    if (error.status === 404 && page.value > 1) {
      page.value = 1
      await load()
      return
    }
    rows.value = []
    count.value = 0
    loadError.value = error.message
  } finally {
    if (request === listRequest) loading.value = false
  }
}

watch(
  () => [selectedEventId.value, selectedItemId.value, selectedRound.value],
  () => {
    page.value = 1
    rows.value = []
    count.value = 0
    load()
  },
)

function changePage(next) {
  page.value = next
  load()
}

/** 成绩单位与排名规则取自列表里的第一行；这一页还没有成绩时为空 */
const sample = computed(() => rows.value[0])
const unit = computed(() => sample.value?.score_unit ?? selectedItem.value?.unit ?? '')
const rankRule = computed(() => sample.value?.rank_rule_label ?? selectedItem.value?.rank_rule_label ?? '')

/** 每个场次（赛程）第一行的前面带一行分组标题 */
function startsGroup(index) {
  const previous = rows.value[index - 1]
  return !previous || previous.schedule_id !== rows.value[index].schedule_id
}

// ---- 本人的成绩（登录的运动员）----
const canViewMine = computed(
  () => auth.isAuthenticated && auth.hasPermission(PERMISSION.RESULT_QUERY_MINE),
)
// 本人在所选赛事里已发布的成绩
const mine = ref([])
// 请求序号：快速切换赛事时只采用最后一次请求的结果
let mineRequest = 0

async function loadMine() {
  const request = ++mineRequest
  const eventId = selectedEventId.value
  mine.value = []
  if (!canViewMine.value || !eventId) return
  try {
    const found = await fetchAll((params) => resultApi.mine({ ...params, event_id: eventId }))
    if (request === mineRequest) mine.value = found
  } catch {
    // 取不到本人的成绩时不影响公开的查询
  }
}

watch(() => [selectedEventId.value, canViewMine.value], loadMine)

// 本人在所选项目、所选轮次里的成绩，按比赛时间排列
const mineHere = computed(() =>
  mine.value.filter(
    (row) =>
      row.item_id === selectedItemId.value &&
      (!selectedRound.value || row.round === selectedRound.value),
  ),
)
// 最靠后的一场（有决赛时就是决赛）
const latestMine = computed(() => mineHere.value.at(-1))

/** 公开的成绩行里没有报名编号：用场次、名次、姓名认出本人的一行 */
function isMine(row) {
  return mineHere.value.some(
    (mine) =>
      mine.schedule_id === row.schedule_id && mine.rank === row.rank && mine.name === row.name,
  )
}

function rankText(row) {
  return row.rank ? `第 ${row.rank} 名` : row.remark
}

/** 点本人的另一项成绩：切到那个项目 */
function pickMine(row) {
  if (row.item_id === selectedItemId.value) return
  updateQuery({ item: row.item_id, round: undefined })
}

// 取不到本人成绩时页面照常可用，所以与列表同时发出
onMounted(() => {
  load()
  loadMine()
})
</script>

<template>
  <div>
    <div class="page-head">
      <div>
        <h1>成绩查询</h1>
        <p>成绩经裁判录入、管理员确认发布后对外公示</p>
      </div>
      <div class="page-actions"></div>
    </div>

    <!-- 三个下拉都是立即生效；拦住表单提交，免得按回车刷新页面 -->
    <form class="filters" @submit.prevent>
      <div class="filter-item">
        <label for="filter-event">赛事</label>
        <select id="filter-event" v-model="eventChoice" class="select">
          <option v-if="!events.length" value="">暂无赛事</option>
          <option v-for="event in eventOptions" :key="event.id" :value="event.id">{{ event.name }}</option>
        </select>
      </div>
      <div class="filter-item">
        <label for="filter-item">项目</label>
        <select id="filter-item" v-model="itemChoice" class="select" :disabled="!selectedEventId">
          <option v-if="!itemOptions.length" value="">暂无项目</option>
          <option v-for="item in itemOptions" :key="item.id" :value="item.id">
            {{ item.name }}（{{ item.group_name }}）
          </option>
        </select>
      </div>
      <div class="filter-item">
        <label for="filter-round">轮次</label>
        <select id="filter-round" v-model="roundChoice" class="select">
          <option value="">全部轮次</option>
          <option v-for="option in ROUND_OPTIONS" :key="option" :value="option">{{ option }}</option>
        </select>
      </div>
    </form>

    <div v-if="!loaded" class="card">
      <div class="state" role="status">
        <span class="spinner" aria-hidden="true"></span>加载中…
      </div>
    </div>
    <div v-else-if="!events.length || !selectedEventId" class="card">
      <div class="state">
        <Icon name="medal" />
        <div class="state-title">暂无赛事</div>
        <p>赛事发布后，可以在这里查询各项目的成绩与名次。</p>
      </div>
    </div>

    <div v-else class="grid">
      <div class="col-4">
        <!-- 原型里是两块统计卡片：我的名次、我的成绩 -->
        <div v-if="latestMine" class="kpi-row kpi-two">
          <div class="stat">
            <div class="stat-label">我的名次</div>
            <div class="stat-value">{{ latestMine.rank ? `第 ${latestMine.rank} 名` : '—' }}</div>
            <div class="stat-delta">
              {{ latestMine.round_label }}<template v-if="!latestMine.rank"> · {{ latestMine.remark }}</template>
            </div>
          </div>
          <div class="stat">
            <div class="stat-label">我的成绩</div>
            <div class="stat-value">{{ formatScore(latestMine.score, latestMine.score_unit) || '—' }}</div>
            <div class="stat-delta">{{ latestMine.score_unit }} · {{ latestMine.item_name }}</div>
          </div>
        </div>

        <section v-if="mine.length" class="card">
          <div class="card-head">
            <div>
              <div class="card-title">我的成绩</div>
              <div class="card-sub">{{ selectedEvent?.name }} 中本人已发布的成绩</div>
            </div>
            <div></div>
          </div>
          <ul class="list">
            <li v-for="row in mine" :key="`${row.schedule_id}-${row.registration_id}`">
              <button
                type="button"
                class="list-pick"
                :class="{ on: row.item_id === selectedItemId }"
                @click="pickMine(row)"
              >
                <span class="pick-text">
                  <span class="strong">{{ row.item_name }}</span><br>
                  <span class="small muted">{{ row.round_label }} · {{ formatDateTime(row.start_time) }}</span>
                </span>
                <span class="row">
                  <span class="strong">{{ rankText(row) }}</span>
                  <span class="num muted">{{ formatScore(row.score, row.score_unit) || '—' }}</span>
                </span>
              </button>
            </li>
          </ul>
        </section>

        <section class="card mt16">
          <div class="card-head">
            <div><div class="card-title">比赛信息</div></div>
            <div></div>
          </div>
          <div class="card-body">
            <dl class="kv">
              <dt>赛事</dt><dd>{{ selectedEvent?.name || '—' }}</dd>
              <dt>项目</dt>
              <dd>
                <template v-if="selectedItem">{{ selectedItem.name }} · {{ selectedItem.group_name }}</template>
                <template v-else>—</template>
              </dd>
              <dt>轮次</dt><dd>{{ selectedRound || '全部轮次' }}</dd>
              <dt>排名规则</dt><dd>{{ rankRule || '—' }}</dd>
              <dt>成绩单位</dt><dd>{{ unit || '—' }}</dd>
              <dt>已发布成绩</dt><dd>{{ formatCount(count) }} 条</dd>
            </dl>
          </div>
        </section>
      </div>

      <section class="card col-8">
        <div class="card-head">
          <div>
            <div class="card-title">
              {{ selectedItem ? `${selectedItem.name} · ${selectedItem.group_name} · 成绩与名次` : '成绩与名次' }}
            </div>
            <div class="card-sub">名次按场次计算{{ rankRule ? ` · ${rankRule}` : '' }}</div>
          </div>
          <span v-if="loading" class="row small muted" role="status">
            <span class="spinner spinner-sm" aria-hidden="true"></span>加载中…
          </span>
          <div v-else></div>
        </div>

        <div v-if="loading && !rows.length" class="state" role="status">
          <span class="spinner" aria-hidden="true"></span>加载中…
        </div>
        <div v-else-if="loadError" class="state">
          <Icon name="refresh" />
          <div class="state-title">成绩加载失败</div>
          <p>{{ loadError }}</p>
          <button type="button" class="btn" @click="load">重试</button>
        </div>
        <div v-else-if="!selectedItemId" class="state">
          <Icon name="clipboard" />
          <div class="state-title">这场比赛还没有比赛项目</div>
          <p>管理员维护好比赛项目后会显示在这里。</p>
        </div>
        <div v-else-if="!rows.length" class="state">
          <Icon name="medal" />
          <div class="state-title">还没有已发布的成绩</div>
          <p>裁判录入成绩、管理员确认发布后会显示在这里。</p>
        </div>
        <div v-else class="table-wrap" :aria-busy="loading">
          <table class="tbl">
            <thead>
              <tr>
                <th scope="col" class="num">名次</th>
                <th scope="col">姓名 / 单位</th>
                <th scope="col" class="num">成绩（{{ unit }}）</th>
                <th scope="col" class="num">得分</th>
                <th scope="col">备注</th>
              </tr>
            </thead>
            <tbody>
              <template v-for="(row, index) in rows" :key="`${row.schedule_id}-${index}`">
                <tr v-if="startsGroup(index)" class="group">
                  <th colspan="5" scope="rowgroup">
                    {{ row.round_label }} · {{ formatDateTime(row.start_time) }} · {{ row.venue }}
                    <template v-if="row.judge_name"> · 录入裁判 {{ row.judge_name }}</template>
                  </th>
                </tr>
                <!-- 原型里本人的一行高亮 -->
                <tr :class="{ top: isMine(row) }">
                  <td class="num strong">{{ row.rank ?? '—' }}</td>
                  <td>
                    <span class="row">
                      <UserAvatar :name="row.name" />
                      <span>
                        <span class="strong">{{ row.name }}</span><br>
                        <span class="small muted">{{ row.unit || '—' }}</span>
                      </span>
                    </span>
                  </td>
                  <td class="num">{{ formatScore(row.score, row.score_unit) || '—' }}</td>
                  <td class="num">{{ row.points }}</td>
                  <td>
                    <BaseTag v-if="row.remark !== '正常'" :label="row.remark" :variant="REMARK_TAG[row.remark] ?? ''" />
                    <span v-else class="muted">—</span>
                  </td>
                </tr>
              </template>
            </tbody>
          </table>
        </div>

        <div v-if="!loading && !loadError" class="pager">
          <span>共 {{ count }} 条成绩</span>
          <BasePagination :page="page" :page-size="PAGE_SIZE" :total="count" @change="changePage" />
        </div>
      </section>
    </div>
  </div>
</template>

<style scoped>
/* 原型样式表里没有的结构样式：只用已有的令牌，不新增颜色值 */
/* 两块统计卡片并排（原型 results_query.html） */
.kpi-two {
  grid-template-columns: repeat(2, 1fr);
}
.kpi-two .stat-value {
  font-size: 24px;
}
/* 「我的成绩」里可以点的一行：整行是按钮 */
.list-pick {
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
.list-pick:hover .pick-text {
  color: var(--brand-text);
}
.list-pick.on .pick-text {
  color: var(--brand-text);
  font-weight: 600;
}
.pick-text {
  min-width: 0;
  overflow-wrap: anywhere;
}
</style>
