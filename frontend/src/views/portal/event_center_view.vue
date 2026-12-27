<script setup>
// 赛事中心（原型 events.html）：左侧赛事列表（可按状态筛选、分页），右侧赛事详情与比赛项目表。
// 公开页面，不要求登录。所选赛事记在地址栏的 event 参数里，分享地址、前进后退都能回到同一场赛事。
// 每行的「报名」指向在线报名页；未登录或没有权限时由路由守卫带到登录页或本人首页。
import { computed, onMounted, ref, watch } from 'vue'
import { RouterLink, useRoute, useRouter } from 'vue-router'

import { eventApi } from '@/api/event'
import BaseDialog from '@/components/base_dialog.vue'
import Icon from '@/components/base_icon.vue'
import BasePagination from '@/components/base_pagination.vue'
import PortalEventTag from '@/components/portal_event_tag.vue'
import { formatCount, formatDate, formatDateRange, formatRegistrationTime } from '@/utils/format'

const PAGE_SIZE = 8
const STATUS_OPTIONS = ['进行中', '报名中', '未开始', '已结束']

const route = useRoute()
const router = useRouter()

const status = ref('')
const page = ref(1)
const events = ref([])
const count = ref(0)
const loading = ref(false)
const loadError = ref('')

const detail = ref(null)
const detailLoading = ref(false)
const detailError = ref('')
// 「规则」对话框正在展示的比赛项目
const ruleTarget = ref(null)

const selectedId = computed(() => Number(route.query.event) || 0)
// 两处空状态共用的文字
const emptyTitle = computed(() => (status.value ? `没有${status.value}的赛事` : '暂无赛事'))
const emptyText = computed(() =>
  status.value ? '换个状态看看，或查看全部赛事。' : '赛事发布后，可以在这里查看比赛项目与竞赛规则。',
)

// 请求序号：快速切换赛事时只采用最后一次请求的结果
let detailRequest = 0

async function load() {
  loading.value = true
  loadError.value = ''
  try {
    const params = { page: page.value, page_size: PAGE_SIZE }
    if (status.value) params.status = status.value
    const { data } = await eventApi.list(params)
    events.value = data.results
    count.value = data.count
    // 当前页超出范围（如筛选后条数变少）时回到最后一页
    const lastPage = Math.max(1, Math.ceil(data.count / PAGE_SIZE))
    if (page.value > lastPage) {
      page.value = lastPage
      await load()
    }
  } catch (error) {
    events.value = []
    count.value = 0
    loadError.value = error.message
  } finally {
    loading.value = false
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

/** 选中一场赛事：写进地址栏，详情随之刷新 */
function selectEvent(id, { replace = false } = {}) {
  const query = { ...route.query }
  if (id) query.event = String(id)
  else delete query.event
  const target = { name: 'event-center', query }
  return replace ? router.replace(target) : router.push(target)
}

/** 当前列表里没有选中的赛事时，改为选中这一页的第一场；列表为空时清除选择 */
async function ensureSelection() {
  if (events.value.some((event) => event.id === selectedId.value)) return
  await selectEvent(events.value[0]?.id || 0, { replace: true })
}

function eventLink(event) {
  return { name: 'event-center', query: { ...route.query, event: String(event.id) } }
}

async function search() {
  page.value = 1
  await load()
  await ensureSelection()
}

function resetStatus() {
  status.value = ''
  search()
}

function changePage(next) {
  page.value = next
  load().then(ensureSelection)
}

/** 操作列的文字：能报名时返回空串，否则写明原因。不能报名的原因由服务端给出，不用浏览器的时间推算 */
function blockedText(item) {
  if (item.is_full) return '已满'
  if (!detail.value.registration_open) return detail.value.registration_closed_reason || '未开放'
  return ''
}

function eventDates(event) {
  const start = formatDate(event.start_date)
  const end = formatDate(event.end_date)
  return start === end ? start : `${start} 至 ${end}`
}

function registrationText(event) {
  if (!event.reg_deadline) return '未开放'
  const deadline = formatRegistrationTime(event.reg_deadline)
  return event.reg_start ? `${formatRegistrationTime(event.reg_start)} 至 ${deadline}` : `即日起至 ${deadline}`
}

onMounted(async () => {
  await load()
  const wanted = selectedId.value
  if (wanted) {
    // 地址栏里指定的赛事不在当前页时，也按编号取详情；取不到（如已被删除）时退回列表的第一场
    const loaded = await loadDetail()
    if (!loaded && wanted === selectedId.value && events.value.length) {
      await selectEvent(events.value[0].id, { replace: true })
    }
    return
  }
  await ensureSelection()
})

watch(selectedId, loadDetail)
</script>

<template>
  <div>
    <div class="page-head">
      <div>
        <h1>赛事中心</h1>
        <p>浏览已发布的赛事，查看比赛项目与竞赛规则</p>
      </div>
      <div class="page-actions"></div>
    </div>

    <div class="grid">
      <section class="card col-4">
        <div class="card-head">
          <div><div class="card-title">赛事列表</div></div>
          <select v-model="status" class="select status-select" aria-label="按状态筛选赛事" @change="search">
            <option value="">全部状态</option>
            <option v-for="option in STATUS_OPTIONS" :key="option" :value="option">{{ option }}</option>
          </select>
        </div>

        <div v-if="loading && !events.length" class="state" role="status">
          <span class="spinner" aria-hidden="true"></span>加载中…
        </div>
        <div v-else-if="loadError" class="state">
          <Icon name="refresh" />
          <div class="state-title">加载失败</div>
          <p>{{ loadError }}</p>
          <button type="button" class="btn" @click="load">重试</button>
        </div>
        <div v-else-if="!events.length" class="state">
          <Icon name="trophy" />
          <div class="state-title">{{ emptyTitle }}</div>
          <p>{{ status ? emptyText : '赛事发布后会显示在这里。' }}</p>
          <button v-if="status" type="button" class="btn" @click="resetStatus">查看全部赛事</button>
        </div>
        <ul v-else class="list" :aria-busy="loading">
          <li v-for="event in events" :key="event.id">
            <RouterLink class="event-pick" :class="{ on: event.id === selectedId }" :to="eventLink(event)">
              <span class="strong">{{ event.name }}</span><br>
              <span class="small muted">{{ formatDateRange(event.start_date, event.end_date) }} · {{ event.venue || '地点待定' }}</span>
            </RouterLink>
            <PortalEventTag :status="event.status" />
          </li>
        </ul>

        <div v-if="!loading && !loadError && events.length" class="pager">
          <span>共 {{ formatCount(count) }} 场</span>
          <BasePagination :page="page" :page-size="PAGE_SIZE" :total="count" @change="changePage" />
        </div>
      </section>

      <section class="card col-8">
        <div class="card-head">
          <div class="detail-head">
            <div class="card-title">{{ detail?.name || '赛事详情' }}</div>
            <div v-if="detail" class="card-sub">共 {{ formatCount(detail.item_count) }} 个项目 · 已报名 {{ formatCount(detail.registration_count) }} 人次</div>
          </div>
          <div class="row">
            <span v-if="detailLoading" class="row small muted" role="status">
              <span class="spinner spinner-sm" aria-hidden="true"></span>加载中…
            </span>
            <RouterLink
              v-if="detail?.registration_open"
              class="btn btn-primary btn-sm"
              :to="{ name: 'registration', query: { event: String(detail.id) } }"
            ><Icon name="clipboard" small />在线报名</RouterLink>
          </div>
        </div>

        <div v-if="detailLoading && !detail" class="state" role="status">
          <span class="spinner" aria-hidden="true"></span>加载中…
        </div>
        <div v-else-if="detailError" class="state">
          <Icon name="refresh" />
          <div class="state-title">加载失败</div>
          <p>{{ detailError }}</p>
          <button type="button" class="btn" @click="loadDetail">重试</button>
        </div>
        <div v-else-if="!detail" class="state">
          <Icon name="trophy" />
          <!-- 左侧列表没取到时不写「暂无赛事」，那会让人以为真的没有赛事 -->
          <div class="state-title">{{ loadError ? '暂时无法显示赛事' : emptyTitle }}</div>
          <p>{{ loadError ? '赛事列表没有取到，请在左侧重试。' : emptyText }}</p>
          <button v-if="!loadError && status" type="button" class="btn" @click="resetStatus">查看全部赛事</button>
        </div>
        <div v-else class="card-body" :aria-busy="detailLoading">
          <dl class="kv">
            <dt>比赛时间</dt><dd>{{ eventDates(detail) }}</dd>
            <dt>比赛地点</dt><dd>{{ detail.venue || '待定' }}</dd>
            <dt>主办单位</dt><dd>{{ detail.organizer || '—' }}</dd>
            <dt>报名时间</dt><dd>{{ registrationText(detail) }}</dd>
            <dt>赛事状态</dt><dd><PortalEventTag :status="detail.status" /></dd>
            <dt>赛事简介</dt><dd class="preserve-lines">{{ detail.description || '—' }}</dd>
          </dl>

          <h4 class="section-title">比赛项目</h4>
          <div v-if="!detail.items.length" class="state">
            <Icon name="clipboard" />
            <div class="state-title">比赛项目待发布</div>
            <p>管理员维护好比赛项目后会显示在这里。</p>
          </div>
          <div v-else class="table-wrap">
            <table class="tbl">
              <thead>
                <tr>
                  <th scope="col">项目名称</th>
                  <th scope="col">组别</th>
                  <th scope="col">赛制</th>
                  <th scope="col">排名规则</th>
                  <th scope="col" class="num">限报 / 已报</th>
                  <th scope="col">操作</th>
                </tr>
              </thead>
              <tbody>
                <tr v-for="item in detail.items" :key="item.id">
                  <td>{{ item.name }}</td>
                  <td>{{ item.group_name }}</td>
                  <td>{{ item.format || '—' }}</td>
                  <td>{{ item.rank_rule_label }}</td>
                  <td class="num">{{ item.max_entries }} / {{ item.registered }}</td>
                  <td>
                    <span class="ops">
                      <RouterLink
                        v-if="!blockedText(item)"
                        class="btn btn-link btn-sm"
                        :to="{ name: 'registration', query: { event: String(detail.id) } }"
                      >报名<Icon name="arrow" small /></RouterLink>
                      <span v-else class="small muted">{{ blockedText(item) }}</span>
                      <button type="button" class="btn btn-link btn-sm" @click="ruleTarget = item">规则</button>
                    </span>
                  </td>
                </tr>
              </tbody>
            </table>
          </div>
        </div>
      </section>
    </div>

    <BaseDialog :open="Boolean(ruleTarget)" :title="ruleTarget?.name || '竞赛规则'" @close="ruleTarget = null">
      <dl class="kv">
        <dt>组别</dt><dd>{{ ruleTarget?.group_name }}</dd>
        <dt>赛制</dt><dd>{{ ruleTarget?.format || '—' }}</dd>
        <dt>排名规则</dt><dd>{{ ruleTarget?.rank_rule_label }}</dd>
        <dt>成绩单位</dt><dd>{{ ruleTarget?.unit }}</dd>
        <dt>限报人数</dt><dd>{{ ruleTarget?.max_entries }}</dd>
      </dl>
      <h4 class="section-title">竞赛规则</h4>
      <p v-if="ruleTarget?.rule" class="preserve-lines">{{ ruleTarget.rule }}</p>
      <p v-else class="muted">未填写竞赛规则</p>
      <template #footer>
        <button type="button" class="btn" data-autofocus @click="ruleTarget = null">关闭</button>
      </template>
    </BaseDialog>
  </div>
</template>

<style scoped>
/* 原型样式表里没有的几处结构样式：只用已有的令牌，不新增颜色值 */
.status-select{width:120px;flex:none}
.detail-head{min-width:0}
.event-pick{min-width:0;overflow-wrap:anywhere}
.list[aria-busy="true"]{opacity:.6;pointer-events:none}
/* 赛事简介与竞赛规则保留管理员填写时的换行 */
.preserve-lines{white-space:pre-line;overflow-wrap:anywhere}
</style>
