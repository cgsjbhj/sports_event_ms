<script setup>
// 运动员注册页（原型 register.html）。注册成功后跳到登录页并提示，不自动登录。
// 「学院 / 单位」用文本输入：方案没有固定的学院名单。
import { reactive, ref } from 'vue'
import { RouterLink, useRouter } from 'vue-router'

import AuthLayout from '@/layouts/auth_layout.vue'
import FormField from '@/components/form_field.vue'
import { authApi } from '@/api/auth'
import { toast } from '@/components/toast'
import { focusFirstInvalid, splitApiError } from '@/utils/form_errors'
import { rules, normalizePhone, validateFields, PHONE_PATTERN, STUDENT_NO_PATTERN, USERNAME_PATTERN } from '@/utils/validators'

const FIELDS = ['username', 'password', 'confirm_password', 'real_name', 'student_no', 'unit', 'phone']
const RULES = {
  username: [rules.required('用户名'), rules.pattern(USERNAME_PATTERN, '用户名须为 4–20 位字母、数字或下划线')],
  password: [rules.required('密码'), rules.password()],
  confirm_password: [rules.required('确认密码'), rules.sameAs('password', '两次输入的密码不一致')],
  real_name: [rules.required('姓名'), rules.minLength(2, '姓名'), rules.maxLength(50, '姓名')],
  student_no: [rules.required('学号'), rules.pattern(STUDENT_NO_PATTERN, '学号须为 4–20 位字母或数字')],
  unit: [rules.required('学院 / 单位'), rules.maxLength(100, '学院 / 单位')],
  phone: [rules.required('联系电话'), rules.pattern(PHONE_PATTERN, '请输入正确的手机号或固定电话')],
}

const router = useRouter()

const formRef = ref(null)
const form = reactive({
  username: '',
  password: '',
  confirm_password: '',
  real_name: '',
  student_no: '',
  unit: '',
  phone: '',
})
const errors = reactive(Object.fromEntries(FIELDS.map((field) => [field, ''])))
const formErrors = ref([])
const loading = ref(false)

function resetErrors() {
  for (const field of FIELDS) errors[field] = ''
  formErrors.value = []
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
  const found = validateFields(values, RULES)
  if (Object.keys(found).length) {
    Object.assign(errors, found)
    focusFirstInvalid(formRef)
    return
  }
  loading.value = true
  try {
    await authApi.register(values)
    toast.success('注册成功，请登录')
    router.replace({ name: 'login' })
  } catch (error) {
    // 400：字段校验（含用户名 / 学号已被使用）
    const split = splitApiError(error, FIELDS)
    Object.assign(errors, split.fieldErrors)
    formErrors.value = split.formErrors
    if (Object.keys(split.fieldErrors).length) focusFirstInvalid(formRef)
  } finally {
    loading.value = false
  }
}
</script>

<template>
  <AuthLayout
    brand-title="注册运动员账号，在线完成赛事报名"
    brand-text="注册后即可选择赛事与项目提交报名申请，并查询个人赛程与成绩。裁判与管理员账号由管理员统一创建。"
    heading="创建账号"
    heading-sub="运动员注册"
  >
    <form ref="formRef" novalidate @submit.prevent="submit">
      <div v-if="formErrors.length" class="form-alert" role="alert">
        <ul><li v-for="message in formErrors" :key="message">{{ message }}</li></ul>
      </div>
      <div class="form-grid form-grid-1">
        <FormField label="用户名" required :error="errors.username">
          <template #default="{ control }">
            <input v-bind="control" v-model="form.username" class="input" type="text" autocomplete="username" maxlength="20" placeholder="4–20 位字母、数字或下划线">
          </template>
        </FormField>
        <FormField label="密码" required :error="errors.password">
          <template #default="{ control }">
            <input v-bind="control" v-model="form.password" class="input" type="password" autocomplete="new-password" maxlength="64" placeholder="至少 8 位，包含字母和数字">
          </template>
        </FormField>
        <FormField label="确认密码" required :error="errors.confirm_password">
          <template #default="{ control }">
            <input v-bind="control" v-model="form.confirm_password" class="input" type="password" autocomplete="new-password" maxlength="64" placeholder="再次输入密码">
          </template>
        </FormField>
        <FormField label="姓名" required :error="errors.real_name">
          <template #default="{ control }">
            <input v-bind="control" v-model="form.real_name" class="input" type="text" autocomplete="name" maxlength="50">
          </template>
        </FormField>
        <FormField label="学号" required :error="errors.student_no">
          <template #default="{ control }">
            <input v-bind="control" v-model="form.student_no" class="input" type="text" maxlength="20" placeholder="4–20 位字母或数字">
          </template>
        </FormField>
        <FormField label="学院 / 单位" required :error="errors.unit">
          <template #default="{ control }">
            <input v-bind="control" v-model="form.unit" class="input" type="text" maxlength="100" placeholder="如：信息工程学院">
          </template>
        </FormField>
        <FormField label="联系电话" required :error="errors.phone">
          <template #default="{ control }">
            <input v-bind="control" v-model="form.phone" class="input" type="tel" autocomplete="tel" maxlength="20" placeholder="手机号或带区号的固定电话">
          </template>
        </FormField>
      </div>
      <div class="mt16">
        <button type="submit" class="btn btn-primary" :disabled="loading">{{ loading ? '注册中…' : '注　册' }}</button>
      </div>
      <p class="small muted mt12">已有账号？<RouterLink :to="{ name: 'login' }">去登录</RouterLink></p>
    </form>
  </AuthLayout>
</template>
