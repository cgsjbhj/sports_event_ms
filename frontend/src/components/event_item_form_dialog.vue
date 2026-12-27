<script setup>
// 新增 / 编辑比赛项目的对话框（F-06）。字段、必填项与校验规则同后端的 EventItemWriteSerializer。
// 所属赛事由父组件传入；保存成功后通知父组件刷新项目表。
import { computed, reactive, ref, watch } from 'vue'

import BaseDialog from './base_dialog.vue'
import FormField from './form_field.vue'
import { toast } from './toast'
import { eventApi } from '@/api/event'
import { focusFirstInvalid, splitApiError } from '@/utils/form_errors'
import { rules, validateFields } from '@/utils/validators'

const props = defineProps({
  open: { type: Boolean, default: false },
  // 编辑时传入项目对象，新增时为 null
  item: { type: Object, default: null },
  // 所属赛事
  event: { type: Object, default: null },
})
const emit = defineEmits(['close', 'saved'])

const FIELDS = ['name', 'group_name', 'format', 'rank_rule', 'unit', 'max_entries', 'rule']
const MAX_ENTRIES_LIMIT = 9999
const RANK_RULES = [
  { value: 'asc', label: '用时短者名次在前' },
  { value: 'desc', label: '成绩大者名次在前' },
]
const UNITS = ['秒', '米', '次']

const isEdit = computed(() => Boolean(props.item))
const title = computed(() => (isEdit.value ? '编辑项目' : '新增项目'))

const formRef = ref(null)
const form = reactive({
  name: '',
  group_name: '',
  format: '',
  rank_rule: '',
  unit: '',
  max_entries: '',
  rule: '',
})
const errors = reactive(Object.fromEntries(FIELDS.map((field) => [field, ''])))
const formErrors = ref([])
const saving = ref(false)

// 限报人数：1 到 9999 的整数。是否必填另行判断
function maxEntriesRule(value) {
  const text = String(value ?? '').trim()
  if (!/^\d+$/.test(text)) return '限报人数须是整数'
  const number = Number(text)
  if (number < 1) return '限报人数须大于 0'
  if (number > MAX_ENTRIES_LIMIT) return `限报人数不能超过 ${MAX_ENTRIES_LIMIT}`
  return ''
}

const FIELD_RULES = {
  name: [rules.required('项目名称'), rules.maxLength(50, '项目名称')],
  group_name: [rules.required('组别'), rules.maxLength(20, '组别')],
  format: [rules.maxLength(50, '赛制')],
  rank_rule: [rules.requiredChoice('排名规则')],
  unit: [rules.requiredChoice('成绩单位')],
  max_entries: [rules.required('限报人数'), maxEntriesRule],
  rule: [rules.maxLength(2000, '竞赛规则')],
}

function resetErrors() {
  for (const field of FIELDS) errors[field] = ''
  formErrors.value = []
}

// 每次打开时用项目数据（新增时为空）重置表单
function reset() {
  const source = props.item || {}
  Object.assign(form, {
    name: source.name ?? '',
    group_name: source.group_name ?? '',
    format: source.format ?? '',
    rank_rule: source.rank_rule ?? '',
    unit: source.unit ?? '',
    max_entries: source.max_entries ?? '',
    rule: source.rule ?? '',
  })
  resetErrors()
}

// 打开时重置；关闭时不重置，避免淡出动画里表单闪成空白
watch(
  () => props.open,
  (open) => {
    if (open) reset()
  },
  { immediate: true },
)

function close() {
  if (!saving.value) emit('close')
}

async function submit() {
  resetErrors()
  const values = {
    name: form.name.trim(),
    group_name: form.group_name.trim(),
    format: form.format.trim(),
    rank_rule: form.rank_rule,
    unit: form.unit,
    max_entries: form.max_entries,
    rule: form.rule.trim(),
  }
  const found = validateFields(values, FIELD_RULES)
  if (Object.keys(found).length) {
    Object.assign(errors, found)
    focusFirstInvalid(formRef)
    return
  }
  const payload = {
    name: values.name,
    group_name: values.group_name,
    format: values.format,
    rank_rule: values.rank_rule,
    unit: values.unit,
    max_entries: Number(values.max_entries),
    rule: values.rule,
  }
  saving.value = true
  try {
    const { data } = await (isEdit.value
      ? eventApi.updateItem(props.item.id, payload)
      : eventApi.createItem(props.event.id, payload))
    toast.success(isEdit.value ? '修改成功' : '新增成功')
    emit('saved', data)
  } catch (error) {
    // 409：限报人数不能小于已报人数；400：字段校验
    const split = splitApiError(error, FIELDS)
    Object.assign(errors, split.fieldErrors)
    formErrors.value = split.formErrors
    if (Object.keys(split.fieldErrors).length) focusFirstInvalid(formRef)
  } finally {
    saving.value = false
  }
}
</script>

<template>
  <BaseDialog :open="open" :title="title" :close-on-overlay="!saving" @close="close">
    <form id="event-item-form" ref="formRef" novalidate @submit.prevent="submit">
      <div v-if="formErrors.length" class="form-alert" role="alert">
        <ul><li v-for="message in formErrors" :key="message">{{ message }}</li></ul>
      </div>
      <div class="form-grid">
        <FormField label="项目名称" required :error="errors.name">
          <template #default="{ control }">
            <input v-bind="control" v-model="form.name" class="input" type="text" maxlength="50" placeholder="如：男子 100 米" data-autofocus />
          </template>
        </FormField>

        <FormField label="组别" required :error="errors.group_name" hint="如：男子组、女子组">
          <template #default="{ control }">
            <input v-bind="control" v-model="form.group_name" class="input" type="text" maxlength="20" />
          </template>
        </FormField>

        <FormField label="赛制" :error="errors.format" hint="选填，如：预赛 + 决赛、决赛">
          <template #default="{ control }">
            <input v-bind="control" v-model="form.format" class="input" type="text" maxlength="50" />
          </template>
        </FormField>

        <FormField label="限报人数" required :error="errors.max_entries">
          <template #default="{ control }">
            <input v-bind="control" v-model="form.max_entries" class="input" type="number" min="1" :max="MAX_ENTRIES_LIMIT" step="1" />
          </template>
        </FormField>

        <FormField label="排名规则" required :error="errors.rank_rule">
          <template #default="{ control }">
            <select v-bind="control" v-model="form.rank_rule" class="select">
              <option value="" disabled>请选择排名规则</option>
              <option v-for="option in RANK_RULES" :key="option.value" :value="option.value">{{ option.label }}</option>
            </select>
          </template>
        </FormField>

        <FormField label="成绩单位" required :error="errors.unit" hint="径赛填秒，田赛填米，计数类项目填次">
          <template #default="{ control }">
            <select v-bind="control" v-model="form.unit" class="select">
              <option value="" disabled>请选择成绩单位</option>
              <option v-for="unit in UNITS" :key="unit" :value="unit">{{ unit }}</option>
            </select>
          </template>
        </FormField>

        <FormField class="span-2" label="竞赛规则" :error="errors.rule" hint="选填">
          <template #default="{ control }">
            <textarea v-bind="control" v-model="form.rule" class="input" rows="4" maxlength="2000"></textarea>
          </template>
        </FormField>
      </div>
    </form>
    <template #footer>
      <button type="button" class="btn" :disabled="saving" @click="close">取消</button>
      <button type="submit" form="event-item-form" class="btn btn-primary" :disabled="saving">
        {{ saving ? '保存中…' : '保存' }}
      </button>
    </template>
  </BaseDialog>
</template>

<style scoped>
/* 对话框里的两列表单中跨两列的字段（落在 FormField 的根元素上） */
.span-2 {
  grid-column: 1 / -1;
}
</style>
