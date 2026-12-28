<script setup>
// 一场赛程的录入表（只读）：管理员在「成绩管理」里预览待发布的成绩、查看已发布的成绩。
// 行的先后与导出的成绩表一致：有名次的按名次在前，弃权、犯规的在后，还没录的最后。
import { computed, ref, watch } from 'vue'
import { resultApi } from '@/api/result'
import BaseDialog from './base_dialog.vue'
import BaseTag from './base_tag.vue'
import Icon from './base_icon.vue'
import ResultStatusTag from './result_status_tag.vue'
import UserAvatar from './user_avatar.vue'
import { formatClock, formatDate, formatScore } from '@/utils/format'
import { REMARK_TAG } from '@/utils/status_labels'

const props = defineProps({
  open: { type: Boolean, default: false },
  // 要查看的赛程；关闭时为 null
  schedule: { type: Object, default: null },
})
const emit = defineEmits(['close'])

const sheet = ref(null)
const loading = ref(false)
const loadError = ref('')
// 请求序号：连续点开不同的赛程时只采用最后一次请求的结果
let request = 0

const title = computed(() =>
  props.schedule ? `${props.schedule.item_name} · ${props.schedule.round_label}` : '录入表',
)

async function load() {
  const current = ++request
  const id = props.schedule?.id
  sheet.value = null
  loadError.value = ''
  if (!id) return
  loading.value = true
  try {
    const { data } = await resultApi.sheet(id)
    // 期间又点开了别的赛程：丢弃这次过期的响应
    if (current !== request) return
    sheet.value = data
  } catch (error) {
    if (current !== request) return
    loadError.value = error.message
  } finally {
    if (current === request) loading.value = false
  }
}

watch(
  () => [props.open, props.schedule?.id],
  ([isOpen]) => {
    if (isOpen) load()
  },
  { immediate: true },
)

/** 行的先后分组：1 有名次的，2 弃权、犯规的，3 还没录的 */
function groupOf(row) {
  if (row.remark !== '正常') return 2
  return row.score === null ? 3 : 1
}

const rows = computed(() =>
  [...(sheet.value?.results ?? [])].sort(
    (a, b) => groupOf(a) - groupOf(b) || (a.rank ?? 0) - (b.rank ?? 0),
  ),
)
</script>

<template>
  <BaseDialog :open="open" :title="title" @close="emit('close')">
    <div v-if="loading" class="state" role="status">
      <span class="spinner" aria-hidden="true"></span>加载中…
    </div>
    <div v-else-if="loadError" class="state">
      <Icon name="refresh" />
      <div class="state-title">录入表加载失败</div>
      <p>{{ loadError }}</p>
      <button type="button" class="btn" @click="load">重试</button>
    </div>
    <template v-else-if="sheet">
      <dl class="kv mb12">
        <dt>赛程编号</dt><dd>{{ sheet.schedule_no }}</dd>
        <dt>比赛时间</dt>
        <dd>{{ formatDate(sheet.start_time) }} {{ formatClock(sheet.start_time) }}–{{ formatClock(sheet.end_time) }}</dd>
        <dt>场地</dt><dd>{{ sheet.venue }}</dd>
        <dt>录入裁判</dt><dd>{{ sheet.judge_name || '—' }}</dd>
        <dt>录入进度</dt><dd>{{ sheet.entered_count }} / {{ sheet.participant_count }} 人</dd>
        <dt>成绩状态</dt><dd><ResultStatusTag :status="sheet.result_status" /></dd>
      </dl>

      <div class="table-wrap">
        <table class="tbl">
          <thead>
            <tr>
              <th scope="col" class="num">序号</th>
              <th scope="col">姓名 / 学号</th>
              <th scope="col" class="num">成绩（{{ sheet.score_unit }}）</th>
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
                    <span class="small muted">{{ row.student_no || '—' }}</span>
                  </span>
                </span>
              </td>
              <td class="num">{{ formatScore(row.score, sheet.score_unit) || '—' }}</td>
              <td class="num strong">{{ row.rank ?? '—' }}</td>
              <td class="num">{{ row.points }}</td>
              <td>
                <BaseTag v-if="row.remark !== '正常'" :label="row.remark" :variant="REMARK_TAG[row.remark] ?? ''" />
                <span v-else class="muted">—</span>
              </td>
            </tr>
          </tbody>
        </table>
      </div>
    </template>

    <template #footer>
      <button type="button" class="btn" data-autofocus @click="emit('close')">关闭</button>
    </template>
  </BaseDialog>
</template>
