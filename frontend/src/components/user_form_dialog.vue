<script setup>
// 新增 / 编辑用户的对话框。新增含用户名与密码；编辑不含用户名（只读展示），密码选填表示重置。
// 角色为运动员时学号必填；角色下拉的选项由父组件从 GET /roles 取得后传入。
import { computed, reactive, ref, watch } from 'vue'

import FormField from './form_field.vue'
import BaseDialog from './base_dialog.vue'
import { toast } from './toast'
import { userApi } from '@/api/user'
import { focusFirstInvalid, splitApiError } from '@/utils/form_errors'
import { PHONE_PATTERN, STUDENT_NO_PATTERN, USERNAME_PATTERN, normalizePhone, rules, validateFields } from '@/utils/validators'

const props = defineProps({
  open: { type: Boolean, default: false },
  // 编辑时传入用户对象，新增时为 null
  user: { type: Object, default: null },
  roles: { type: Array, default: () => [] },
})
const emit = defineEmits(['close', 'saved'])

const FIELDS = ['username', 'password', 'real_name', 'role', 'student_no', 'unit', 'phone']

const isEdit = computed(() => Boolean(props.user))
const title = computed(() => (isEdit.value ? '编辑用户' : '新增用户'))

const formRef = ref(null)
const form = reactive({
  username: '',
  password: '',
  real_name: '',
  role: '',
  student_no: '',
  unit: '',
  phone: '',
})
const errors = reactive(Object.fromEntries(FIELDS.map((field) => [field, ''])))
const formErrors = ref([])
const saving = ref(false)

// 规则随表单变化：编辑时密码选填、用户名不校验；角色为运动员时学号必填
const fieldRules = computed(() => {
  const athlete = form.role === 'athlete'
  return {
    username: isEdit.value
      ? []
      : [rules.required('用户名'), rules.pattern(USERNAME_PATTERN, '用户名须为 4–20 位字母、数字或下划线')],
    password: isEdit.value ? [rules.password()] : [rules.required('密码'), rules.password()],
    real_name: [rules.required('姓名'), rules.minLength(2, '姓名'), rules.maxLength(50, '姓名')],
    role: [rules.requiredChoice('角色')],
    student_no: [
      athlete ? rules.required('学号') : () => '',
      rules.pattern(STUDENT_NO_PATTERN, '学号须为 4–20 位字母或数字'),
    ],
    unit: [rules.maxLength(100, '学院 / 单位')],
    phone: [rules.pattern(PHONE_PATTERN, '请输入正确的手机号或固定电话')],
  }
})

function resetErrors() {
  for (const field of FIELDS) errors[field] = ''
  formErrors.value = []
}

// 每次打开时用用户数据（新增时为空）重置表单
function reset() {
  const source = props.user || {}
  Object.assign(form, {
    username: source.username ?? '',
    password: '',
    real_name: source.real_name ?? '',
    role: source.role ?? '',
    student_no: source.student_no ?? '',
    unit: source.unit ?? '',
    phone: source.phone ?? '',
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
    ...form,
    username: form.username.trim(),
    real_name: form.real_name.trim(),
    student_no: form.student_no.trim(),
    unit: form.unit.trim(),
    phone: normalizePhone(form.phone),
  }
  const found = validateFields(values, fieldRules.value)
  if (Object.keys(found).length) {
    Object.assign(errors, found)
    focusFirstInvalid(formRef)
    return
  }
  const payload = {
    real_name: values.real_name,
    role: values.role,
    student_no: values.student_no,
    unit: values.unit,
    phone: values.phone,
  }
  if (!isEdit.value) {
    payload.username = values.username
    payload.password = values.password
  } else if (values.password) {
    // 编辑时留空表示不改密码，有填写才提交
    payload.password = values.password
  }
  // 选填项留空时不传，由服务端保存为空
  for (const key of ['student_no', 'unit', 'phone']) {
    if (!payload[key]) delete payload[key]
  }
  saving.value = true
  try {
    const { data } = await (isEdit.value ? userApi.update(props.user.id, payload) : userApi.create(payload))
    toast.success(isEdit.value ? '修改成功' : '新增成功')
    emit('saved', data)
  } catch (error) {
    // 409：不能修改自己的角色；400：字段校验（含用户名 / 学号已被使用）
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
    <form id="user-form" ref="formRef" novalidate @submit.prevent="submit">
      <div v-if="formErrors.length" class="form-alert" role="alert">
        <ul><li v-for="message in formErrors" :key="message">{{ message }}</li></ul>
      </div>
      <div class="form-grid">
        <FormField v-if="isEdit" label="用户名" hint="账号创建后不可修改">
          <template #default="{ control }">
            <input v-bind="control" class="input" type="text" :value="user.username" readonly />
          </template>
        </FormField>
        <FormField v-else label="用户名" required :error="errors.username">
          <template #default="{ control }">
            <input v-bind="control" v-model="form.username" class="input" type="text" autocomplete="off" maxlength="20" placeholder="4–20 位字母、数字或下划线" data-autofocus />
          </template>
        </FormField>

        <FormField
          :label="isEdit ? '新密码' : '密码'"
          :required="!isEdit"
          :error="errors.password"
          :hint="isEdit ? '留空表示不修改密码' : '8–64 位，须同时包含字母和数字'"
        >
          <template #default="{ control }">
            <input v-bind="control" v-model="form.password" class="input" type="password" autocomplete="new-password" maxlength="64" />
          </template>
        </FormField>

        <FormField label="姓名" required :error="errors.real_name">
          <template #default="{ control }">
            <input v-bind="control" v-model="form.real_name" class="input" type="text" maxlength="50" />
          </template>
        </FormField>

        <FormField label="角色" required :error="errors.role">
          <template #default="{ control }">
            <select v-bind="control" v-model="form.role" class="select">
              <option value="" disabled>请选择角色</option>
              <option v-for="role in roles" :key="role.code" :value="role.code">{{ role.name }}</option>
            </select>
          </template>
        </FormField>

        <FormField
          label="学号"
          :required="form.role === 'athlete'"
          :error="errors.student_no"
          hint="4–20 位字母或数字；运动员必填，裁判与管理员选填"
        >
          <template #default="{ control }">
            <input v-bind="control" v-model="form.student_no" class="input" type="text" maxlength="20" />
          </template>
        </FormField>

        <FormField label="学院 / 单位" :error="errors.unit" hint="选填">
          <template #default="{ control }">
            <input v-bind="control" v-model="form.unit" class="input" type="text" maxlength="100" />
          </template>
        </FormField>

        <FormField label="联系电话" :error="errors.phone" hint="选填；手机号或带区号的固定电话">
          <template #default="{ control }">
            <input v-bind="control" v-model="form.phone" class="input" type="tel" maxlength="20" />
          </template>
        </FormField>
      </div>
    </form>
    <template #footer>
      <button type="button" class="btn" :disabled="saving" @click="close">取消</button>
      <button type="submit" form="user-form" class="btn btn-primary" :disabled="saving">
        {{ saving ? '保存中…' : '保存' }}
      </button>
    </template>
  </BaseDialog>
</template>
