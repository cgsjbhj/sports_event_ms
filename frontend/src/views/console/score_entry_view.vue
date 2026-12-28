<script setup>
// 成绩录入（原型 score_entry.html，F-15、F-16）：一场赛程的成绩录入表，名次与得分由服务端在提交时计算。
// 只有本场赛程的录入裁判可以录入，且比赛须已结束（没结束的可以在这里提前结束）。
// 「保存」只是暂存，「提交成绩」才计算名次并交给管理员发布；提交后还能再次提交更正，已发布的只能查看。
import { computed, onBeforeUnmount, onMounted, ref } from 'vue'
import { onBeforeRouteLeave, RouterLink, useRoute } from 'vue-router'

import { resultApi } from '@/api/result'
import Icon from '@/components/base_icon.vue'
import JudgeFinishDialog from '@/components/judge_finish_dialog.vue'
import ResultStatusTag from '@/components/result_status_tag.vue'
import { toast } from '@/components/toast'
import UserAvatar from '@/components/user_avatar.vue'
import { focusFirstInvalid, splitApiError } from '@/utils/form_errors'
import { formatClock, formatDate, formatDateTime, formatScore, parseScore } from '@/utils/format'
import { REMARK_OPTIONS } from '@/utils/status_labels'
import { useAuthStore } from '@/stores/auth_store'

const route = useRoute()
const auth = useAuthStore()
const scheduleId = computed(() => Number(route.params.id) || 0)

// 录入表：赛程的信息加 results（参赛名单与已录的成绩）
const sheet = ref(null)
// 输入中的各行；名次与得分不在这里，以服务端算出来的为准
const rows = ref([])
// {报名编号: 服务端返回的成绩记录}，用来显示名次与得分
const recorded = ref(new Map())

const loading = ref(false)
const loadError = ref('')
// 正在进行的那一个动作：'save' | 'submit' | ''
const busy = ref('')
const formErrors = ref([])
// 要提前结束的赛程
const finishTarget = ref(null)
const tableRef = ref(null)
const scoreInputs = ref([])

// 请求序号：切换赛程时只采用最后一次请求的结果
let sheetRequest = 0

const unit = computed(() => sheet.value?.score_unit ?? '')
const published = computed(() => sheet.value?.result_status === '已发布')
const notFinished = computed(() => Boolean(sheet.value) && sheet.value.status !== '已结束')
// 只有本场赛程的录入裁判能录入；管理员等其他有权限的人凭地址进来时只能查看
const isJudge = computed(() => Boolean(sheet.value) && sheet.value.judge === auth.user?.id)
// 已发布的只能查看；比赛没结束的还不能录入；不是录入裁判的只能查看
const locked = computed(() => published.value || notFinished.value || !isJudge.value)
const placeholder = computed(() => (unit.value === '秒' ? '如 11.28 或 1:48.35' : '如 7.25'))
// 只有本场赛程的录入裁判能提前结束比赛
const canFinish = computed(() => isJudge.value)

async function load() {
  if (!scheduleId.value) return
  const request = ++sheetRequest
  loading.value = true
  loadError.value = ''
  try {
    const { data } = await resultApi.sheet(scheduleId.value)
    // 期间又切换过：丢弃这次过期的响应
    if (request !== sheetRequest) return
    applySheet(data)
  } catch (error) {
    // 403：不是本场赛程的录入裁判，或没有成绩录入权限；404：赛程不存在
    if (request !== sheetRequest) return
    sheet.value = null
    rows.value = []
    loadError.value = error.message
  } finally {
    if (request === sheetRequest) loading.value = false
  }
}

/** 用接口返回的录入表重置各行的输入 */
function applySheet(data) {
  sheet.value = data
  recorded.value = new Map(data.results.map((row) => [row.registration_id, row]))
  rows.value = data.results.map((row) => ({
    registration_id: row.registration_id,
    name: row.name,
    student_no: row.student_no,
    unit: row.unit,
    // 径赛达到 60 秒的显示成「分:秒」；弃权、犯规的没有成绩
    text: row.remark === '正常' ? formatScore(row.score, data.score_unit) : '',
    remark: row.remark,
    savedScore: row.score === null ? null : Number(row.score),
    savedRemark: row.remark,
    error: '',
  }))
  formErrors.value = []
}

/** 这一行的成绩换算成交给接口的数值。弃权、犯规的运动员成绩为空 */
function payloadOf(row) {
  if (row.remark !== '正常') {
    return { registration_id: row.registration_id, score: null, remark: row.remark, error: '' }
  }
  const parsed = parseScore(row.text, unit.value)
  return { registration_id: row.registration_id, score: parsed.value, remark: row.remark, error: parsed.error }
}

/** 与服务端已保存的不同的行。只有这些行会交给接口：没给出的运动员保持原样，不会被记成「已录入」 */
function isDirty(row) {
  const next = payloadOf(row)
  return next.error !== '' || next.score !== row.savedScore || next.remark !== row.savedRemark
}

const dirtyCount = computed(() => rows.value.filter(isDirty).length)
// 有未保存的修改时，表里的名次还是上一次提交算出来的，对不上现在的输入：先不显示
const ranksStale = computed(() => dirtyCount.value > 0)

const canSave = computed(() => !locked.value && dirtyCount.value > 0)
const canSubmit = computed(
  () => !locked.value && rows.value.some((row) => payloadOf(row).score !== null),
)

async function save(submit) {
  formErrors.value = []
  for (const row of rows.value) row.error = ''
  const changed = rows.value.filter(isDirty)
  const invalid = changed.filter((row) => payloadOf(row).error)
  if (invalid.length) {
    for (const row of invalid) row.error = payloadOf(row).error
    formErrors.value = [`有 ${invalid.length} 处成绩写得不对，改正后才能${submit ? '提交' : '保存'}`]
    focusFirstInvalid(tableRef)
    return
  }
  // 有改动时只交改动的行；没有改动而直接提交时（例如先保存、后提交），把录了成绩的行再交一遍
  let sending = changed
  if (!sending.length) sending = rows.value.filter((row) => payloadOf(row).score !== null)
  if (!sending.length) {
    formErrors.value = ['还没有录入任何成绩，不能提交']
    return
  }
  busy.value = submit ? 'submit' : 'save'
  try {
    const results = sending.map((row) => {
      const { registration_id, score, remark } = payloadOf(row)
      return { registration_id, score, remark }
    })
    const { data } = await resultApi.enter(scheduleId.value, { submit, results })
    applySheet(data)
    toast.success(submit ? '成绩已提交，等管理员确认发布' : '成绩已保存')
  } catch (error) {
    // 400：成绩写得不对；409：比赛没结束、成绩已发布；403：不是本场赛程的录入裁判
    formErrors.value = splitApiError(error, []).formErrors
  } finally {
    busy.value = ''
  }
}

/** 回车跳到下一个能填的成绩框 */
function focusNext(index) {
  for (let next = index + 1; next < rows.value.length; next++) {
    const input = scoreInputs.value[next]
    if (input && !input.disabled) {
      input.focus()
      input.select()
      return
    }
  }
}

/** 备注改成弃权、犯规时成绩须为空：把成绩框里原来的数字清掉，免得看着像会提交出去 */
function onRemarkChange(row) {
  row.error = ''
  if (row.remark !== '正常') row.text = ''
}

/** 名次与得分：服务端算出来的才算数 */
function rankOf(row) {
  if (ranksStale.value) return '—'
  return recorded.value.get(row.registration_id)?.rank ?? '—'
}

function pointsOf(row) {
  if (ranksStale.value) return '—'
  return recorded.value.get(row.registration_id)?.points ?? 0
}

/** 结束比赛之后重新取录入表 */
function onFinished() {
  finishTarget.value = null
  load()
}

// 回裁判工作台时还是来的那一天
const backTo = computed(() => ({
  name: 'judge-console',
  query: route.query.date ? { date: String(route.query.date) } : {},
}))

// 有没保存的成绩时不让悄悄离开：站内跳转先问一句，刷新或关闭标签页由浏览器提示
onBeforeRouteLeave(() => {
  if (dirtyCount.value && !window.confirm('有还没保存的成绩，确定离开吗？')) return false
  return true
})

function onBeforeUnload(event) {
  if (!dirtyCount.value) return
  event.preventDefault()
  // Chrome 需要设置 returnValue 才会弹出提示
  event.returnValue = ''
}

onMounted(() => {
  window.addEventListener('beforeunload', onBeforeUnload)
  load()
})
onBeforeUnmount(() => window.removeEventListener('beforeunload', onBeforeUnload))
</script>

<template>
  <div>
    <div class="page-head">
      <div>
        <h1>成绩录入</h1>
        <p v-if="sheet">
          {{ sheet.item_name }} · {{ sheet.group_name }} · {{ sheet.round_label }} ·
          {{ formatDateTime(sheet.start_time) }} · {{ sheet.venue }}
        </p>
      </div>
      <div v-if="sheet && !locked" class="page-actions">
        <button type="button" class="btn" :disabled="Boolean(busy) || !canSave" @click="save(false)">
          <Icon name="file" small />{{ busy === 'save' ? '保存中…' : '保存' }}
        </button>
        <button type="button" class="btn btn-primary" :disabled="Boolean(busy) || !canSubmit" @click="save(true)">
          <Icon name="check" small />{{ busy === 'submit' ? '提交中…' : '提交成绩' }}
        </button>
      </div>
    </div>

    <RouterLink v-if="sheet" class="btn btn-link btn-sm back-link" :to="backTo">
      <Icon name="arrow" class="flip" small />返回裁判工作台
    </RouterLink>

    <div v-if="loading && !sheet" class="card">
      <div class="state" role="status">
        <span class="spinner" aria-hidden="true"></span>加载中…
      </div>
    </div>
    <div v-else-if="loadError" class="card">
      <div class="state">
        <Icon name="refresh" />
        <div class="state-title">录入表加载失败</div>
        <p>{{ loadError }}</p>
        <div class="row">
          <button type="button" class="btn" @click="load">重试</button>
          <RouterLink class="btn" :to="backTo">返回裁判工作台</RouterLink>
        </div>
      </div>
    </div>
    <template v-else-if="sheet">
      <div v-if="published" class="alert">
        <Icon name="lock" small />
        <span>
          成绩已发布，只能查看。需要更正时，先由管理员在「成绩管理」里撤回，再由录入裁判重新录入。
        </span>
      </div>
      <div v-else-if="!isJudge" class="alert">
        <Icon name="lock" small />
        <span>只有本场赛程的录入裁判能录入成绩，你在这里只能查看。</span>
      </div>
      <div v-else-if="notFinished" class="alert alert-between">
        <Icon name="timer" small />
        <span>比赛还没结束，结束后才能录入成绩。</span>
        <button
          v-if="canFinish"
          type="button"
          class="btn btn-sm"
          :disabled="Boolean(busy)"
          @click="finishTarget = sheet"
        >结束比赛</button>
      </div>
      <div v-else class="alert">
        <Icon name="medal" small />
        <span>
          提交后由系统按「{{ sheet.rank_rule_label }}」自动计算名次与得分，交给管理员确认发布；
          发布后运动员与观众可以查询。提交之后还能再次提交更正。
        </span>
      </div>

      <div v-if="formErrors.length" class="form-alert mt12" role="alert">
        <ul><li v-for="message in formErrors" :key="message">{{ message }}</li></ul>
      </div>

      <div class="grid mt16">
        <section class="card col-8">
          <div class="card-head">
            <div>
              <div class="card-title">成绩录入表</div>
              <div class="card-sub">
                共 {{ sheet.participant_count }} 人 · 已录 {{ sheet.entered_count }} 人 ·
                {{ ranksStale ? '有未保存的修改，提交后更新名次' : '名次与得分由系统在提交时计算' }}
              </div>
            </div>
            <div>
              <span v-if="dirtyCount" class="tag tag-warn"><i class="dot"></i>{{ dirtyCount }} 处未保存</span>
            </div>
          </div>
          <div ref="tableRef" class="table-wrap">
            <table class="tbl">
              <thead>
                <tr>
                  <th scope="col" class="num">序号</th>
                  <th scope="col">姓名 / 单位</th>
                  <th scope="col">成绩（{{ unit }}）</th>
                  <th scope="col" class="num">名次</th>
                  <th scope="col" class="num">得分</th>
                  <th scope="col">备注</th>
                </tr>
              </thead>
              <tbody>
                <tr v-for="(row, index) in rows" :key="row.registration_id">
                  <td class="num">{{ index + 1 }}</td>
                  <td>
                    <span class="row">
                      <UserAvatar :name="row.name" />
                      <span>
                        <span class="strong">{{ row.name }}</span><br>
                        <span class="small muted">
                          {{ row.unit || '—' }}<template v-if="row.student_no"> · {{ row.student_no }}</template>
                        </span>
                      </span>
                    </span>
                  </td>
                  <td>
                    <!-- 弃权、犯规的运动员成绩须为空，所以备注不是「正常」时成绩框不可填 -->
                    <input
                      :ref="(element) => (scoreInputs[index] = element)"
                      v-model="row.text"
                      class="input score-input"
                      type="text"
                      inputmode="decimal"
                      :placeholder="placeholder"
                      :disabled="locked || row.remark !== '正常'"
                      :aria-label="`${row.name}的成绩`"
                      :aria-invalid="row.error ? 'true' : undefined"
                      @input="row.error = ''"
                      @keydown.enter.prevent="focusNext(index)"
                    />
                    <p v-if="row.error" class="field-error">{{ row.error }}</p>
                  </td>
                  <td class="num strong">{{ rankOf(row) }}</td>
                  <td class="num">{{ pointsOf(row) }}</td>
                  <td>
                    <select
                      v-model="row.remark"
                      class="select"
                      :disabled="locked"
                      :aria-label="`${row.name}的备注`"
                      @change="onRemarkChange(row)"
                    >
                      <option v-for="option in REMARK_OPTIONS" :key="option" :value="option">{{ option }}</option>
                    </select>
                  </td>
                </tr>
              </tbody>
            </table>
          </div>
        </section>

        <aside class="col-4">
          <section class="card">
            <div class="card-head">
              <div><div class="card-title">比赛信息</div></div>
              <div></div>
            </div>
            <div class="card-body">
              <dl class="kv">
                <dt>赛程编号</dt><dd>{{ sheet.schedule_no }}</dd>
                <dt>赛事</dt><dd>{{ sheet.event_name }}</dd>
                <dt>项目 / 组别</dt><dd>{{ sheet.item_name }} · {{ sheet.group_name }}</dd>
                <dt>轮次</dt><dd>{{ sheet.round_label }}</dd>
                <dt>比赛时间</dt>
                <dd>{{ formatDate(sheet.start_time) }} {{ formatClock(sheet.start_time) }}–{{ formatClock(sheet.end_time) }}</dd>
                <dt>场地</dt><dd>{{ sheet.venue }}</dd>
                <dt>录入裁判</dt><dd>{{ sheet.judge_name || '—' }}</dd>
                <dt>排名规则</dt><dd>{{ sheet.rank_rule_label }}</dd>
                <dt>参赛人数</dt><dd>{{ sheet.participant_count }} 人</dd>
                <dt>录入进度</dt><dd>{{ sheet.entered_count }} / {{ sheet.participant_count }}</dd>
                <dt>成绩状态</dt><dd><ResultStatusTag :status="sheet.result_status" /></dd>
              </dl>
            </div>
          </section>
        </aside>
      </div>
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
.back-link {
  margin-bottom: 8px;
}
/* 原型的箭头指向右，返回时指向左 */
.flip {
  transform: scaleX(-1);
}
/* 成绩框下方的提示与下一行拉开一点 */
.field-error {
  margin-top: 4px;
}
/* 「比赛还没结束」的提示条右侧带一个「结束比赛」按钮 */
.alert-between {
  align-items: center;
}
.alert-between .btn {
  margin-left: auto;
  flex: none;
}
</style>
