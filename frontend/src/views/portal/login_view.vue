<script setup>
// 登录页（原型 login.html）：用户名或学号 + 密码；登录后按角色进入工作台，或回到 redirect 指定的页面。
// 原型下方的「原型演示入口」三个按钮是原型专用的，真实应用不需要。
import { reactive, ref } from 'vue'
import { RouterLink, useRoute, useRouter } from 'vue-router'

import AuthLayout from '@/layouts/auth_layout.vue'
import FormField from '@/components/form_field.vue'
import { useAuthStore } from '@/stores/auth_store'
import { focusFirstInvalid, splitApiError } from '@/utils/form_errors'
import { safeRedirect } from '@/utils/navigation'
import { rules, validateFields } from '@/utils/validators'

const FIELDS = ['username', 'password']
const RULES = {
  username: [rules.required('用户名 / 学号'), rules.maxLength(50, '用户名 / 学号')],
  password: [rules.required('密码')],
}

const auth = useAuthStore()
const route = useRoute()
const router = useRouter()

const formRef = ref(null)
const form = reactive({ username: '', password: '' })
const errors = reactive({ username: '', password: '' })
const formErrors = ref([])
const loading = ref(false)

function resetErrors() {
  for (const field of FIELDS) errors[field] = ''
  formErrors.value = []
}

// 登录后的跳转目标只接受站内路径，否则回本人首页
function redirectTarget() {
  return safeRedirect(route.query.redirect) || auth.homePath
}

async function submit() {
  resetErrors()
  const values = { username: form.username.trim(), password: form.password }
  const found = validateFields(values, RULES)
  if (Object.keys(found).length) {
    Object.assign(errors, found)
    focusFirstInvalid(formRef)
    return
  }
  loading.value = true
  try {
    await auth.login(values.username, values.password)
    router.replace(redirectTarget())
  } catch (error) {
    // 401：用户名或密码错误 / 账号已被禁用；400：字段校验
    const split = splitApiError(error, FIELDS)
    Object.assign(errors, split.fieldErrors)
    formErrors.value = split.formErrors
    if (split.fieldErrors.username || split.fieldErrors.password) focusFirstInvalid(formRef)
  } finally {
    loading.value = false
  }
}
</script>

<template>
  <AuthLayout
    brand-title="赛事报名、赛程编排、成绩发布，一站式在线完成"
    brand-text="面向校园与群众性体育赛事，为管理员、裁判、运动员提供统一的线上工作平台，替代表格与纸质登记。"
    heading="欢迎回来"
    heading-sub="登录后按角色进入对应工作台"
  >
    <form ref="formRef" novalidate @submit.prevent="submit">
      <div v-if="formErrors.length" class="form-alert" role="alert">
        <ul><li v-for="message in formErrors" :key="message">{{ message }}</li></ul>
      </div>
      <div class="form-grid form-grid-1">
        <FormField label="用户名 / 学号" required :error="errors.username">
          <template #default="{ control }">
            <input v-bind="control" v-model="form.username" class="input" type="text" autocomplete="username" maxlength="50">
          </template>
        </FormField>
        <FormField label="密码" required :error="errors.password">
          <template #default="{ control }">
            <input v-bind="control" v-model="form.password" class="input" type="password" autocomplete="current-password" maxlength="64">
          </template>
        </FormField>
      </div>
      <div class="mt16">
        <button type="submit" class="btn btn-primary" :disabled="loading">{{ loading ? '登录中…' : '登　录' }}</button>
      </div>
      <p class="small muted mt12">还没有账号？<RouterLink :to="{ name: 'register' }">注册运动员账号</RouterLink></p>
    </form>
  </AuthLayout>
</template>
