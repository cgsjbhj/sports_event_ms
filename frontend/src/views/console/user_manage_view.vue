<script setup>
// 用户管理（原型 admin_users.html）：筛选行、角色说明卡、用户列表与分页；新增 / 编辑 / 启用禁用 / 删除。
// 角色筛选项与新增 / 编辑表单的角色下拉都取自 GET /roles，不在前端写死。
import { computed, onMounted, reactive, ref } from 'vue'

import { roleApi } from '@/api/role'
import { userApi } from '@/api/user'
import BasePagination from '@/components/base_pagination.vue'
import BaseTag from '@/components/base_tag.vue'
import ConfirmDialog from '@/components/confirm_dialog.vue'
import Icon from '@/components/base_icon.vue'
import UserAvatar from '@/components/user_avatar.vue'
import UserFormDialog from '@/components/user_form_dialog.vue'
import { toast } from '@/components/toast'
import { formatCount, maskPhone } from '@/utils/format'

const PAGE_SIZE = 10

// 角色标签的配色（原型：管理员蓝、裁判黄、运动员灰）
const ROLE_TAG = { admin: 'brand', judge: 'warn', athlete: '' }

// 三张角色说明卡（原型文案，描述各角色的默认职责）
const ROLE_CARDS = [
  { code: 'admin', label: '管理员', icon: 'shield', text: '赛事与项目管理、报名审核、赛程编排、成绩发布、用户与公告管理' },
  { code: 'judge', label: '裁判', icon: 'timer', text: '查看执裁赛程，录入并提交比赛成绩' },
  { code: 'athlete', label: '运动员', icon: 'user', text: '注册登录、在线报名、查询个人赛程与成绩、查看公告' },
]

const filters = reactive({ role: '', status: '', keyword: '' })
// 点「查询」后才生效的条件，避免输入时列表反复刷新
const applied = reactive({ ...filters })
const page = ref(1)
const list = ref([])
const count = ref(0)
const loading = ref(false)
const loadError = ref('')

const roles = ref([])
const editor = reactive({ open: false, user: null })
const deleteTarget = ref(null)
const deleteError = ref('')
const deleting = ref(false)
// 正在启用 / 禁用中的用户 id
const busyId = ref(0)

const hasFilter = computed(() => Boolean(applied.role || applied.status !== '' || applied.keyword))
const deleteMessage = computed(() => {
  const target = deleteTarget.value
  return target ? `确定删除用户「${target.real_name}」（${target.username}）？删除后不可恢复。` : ''
})

async function loadRoles() {
  try {
    const { data } = await roleApi.list()
    roles.value = data
  } catch (error) {
    // 角色取不到时列表仍可浏览；表单保存时由服务端校验兜底
    toast.error(`角色列表加载失败：${error.message}`)
  }
}

async function load() {
  loading.value = true
  loadError.value = ''
  try {
    const params = { page: page.value, page_size: PAGE_SIZE }
    if (applied.role) params.role = applied.role
    if (applied.status !== '') params.status = Number(applied.status)
    if (applied.keyword) params.keyword = applied.keyword
    const { data } = await userApi.list(params)
    list.value = data.results
    count.value = data.count
    // 当前页超出范围（如删除了末页唯一一条）时回到最后一页
    const lastPage = Math.max(1, Math.ceil(data.count / PAGE_SIZE))
    if (page.value > lastPage) {
      page.value = lastPage
      await load()
    }
  } catch (error) {
    list.value = []
    count.value = 0
    loadError.value = error.message
  } finally {
    loading.value = false
  }
}

function search() {
  Object.assign(applied, {
    role: filters.role,
    status: filters.status,
    keyword: filters.keyword.trim(),
  })
  page.value = 1
  load()
}

function resetFilters() {
  Object.assign(filters, { role: '', status: '', keyword: '' })
  search()
}

function changePage(next) {
  page.value = next
  load()
}

function openCreate() {
  editor.user = null
  editor.open = true
}

function openEdit(user) {
  editor.user = user
  editor.open = true
}

function closeEditor() {
  editor.open = false
}

async function onSaved() {
  closeEditor()
  await load()
}

async function toggleStatus(user) {
  const next = user.status === 1 ? 0 : 1
  busyId.value = user.id
  try {
    const { data } = await userApi.setStatus(user.id, next)
    toast.success(next === 1 ? `已启用「${data.real_name}」` : `已禁用「${data.real_name}」`)
    await load()
  } catch (error) {
    // 409：不能禁用自己的账号；直接显示接口返回的 message
    toast.error(error.message)
  } finally {
    busyId.value = 0
  }
}

function askDelete(user) {
  deleteError.value = ''
  deleteTarget.value = user
}

function cancelDelete() {
  if (!deleting.value) deleteTarget.value = null
}

async function confirmDelete() {
  const target = deleteTarget.value
  if (!target) return
  deleting.value = true
  deleteError.value = ''
  try {
    const { message } = await userApi.remove(target.id)
    deleteTarget.value = null
    toast.success(message || '删除成功')
    await load()
  } catch (error) {
    // 409：不能删除自己的账号；显示在对话框里，由用户决定重试还是取消
    deleteError.value = error.message
  } finally {
    deleting.value = false
  }
}

onMounted(() => {
  loadRoles()
  load()
})
</script>

<template>
  <div>
    <div class="page-head">
      <div>
        <h1>用户管理</h1>
        <p>维护账号并分配角色，不同角色登录后呈现不同功能菜单</p>
      </div>
      <div class="page-actions">
        <button type="button" class="btn btn-primary" @click="openCreate"><Icon name="plus" small />新增用户</button>
      </div>
    </div>

    <form class="filters" @submit.prevent="search">
      <div class="filter-item">
        <label for="filter-role">角色</label>
        <select id="filter-role" v-model="filters.role" class="select">
          <option value="">全部</option>
          <option v-for="role in roles" :key="role.code" :value="role.code">{{ role.name }}</option>
        </select>
      </div>
      <div class="filter-item">
        <label for="filter-status">状态</label>
        <select id="filter-status" v-model="filters.status" class="select">
          <option value="">全部</option>
          <option value="1">启用</option>
          <option value="0">禁用</option>
        </select>
      </div>
      <div class="filter-item">
        <label for="filter-keyword">关键词</label>
        <input id="filter-keyword" v-model="filters.keyword" class="input" type="search" maxlength="50" placeholder="姓名 / 学号 / 手机号">
      </div>
      <div><button type="submit" class="btn btn-primary btn-sm"><Icon name="search" small />查询</button></div>
    </form>

    <div class="grid mb16">
      <div v-for="card in ROLE_CARDS" :key="card.code" class="card col-4">
        <div class="card-body">
          <div class="row mb8"><Icon :name="card.icon" /><b>{{ card.label }}</b></div>
          <p class="small muted">{{ card.text }}</p>
        </div>
      </div>
    </div>

    <section class="card">
      <div class="card-head">
        <div><div class="card-title">用户列表</div></div>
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
        <button type="button" class="btn" @click="load">重试</button>
      </div>
      <div v-else-if="!list.length" class="state">
        <Icon name="users" />
        <div class="state-title">{{ hasFilter ? '没有符合条件的用户' : '暂无用户' }}</div>
        <p>{{ hasFilter ? '换个条件再查询，或清除筛选。' : '点击右上角「新增用户」创建第一个账号。' }}</p>
        <button v-if="hasFilter" type="button" class="btn" @click="resetFilters">清除筛选</button>
      </div>
      <div v-else class="table-wrap" :aria-busy="loading">
        <table class="tbl">
          <thead>
            <tr>
              <th scope="col">账号</th>
              <th scope="col">姓名 / 单位</th>
              <th scope="col">角色</th>
              <th scope="col">手机号</th>
              <th scope="col">状态</th>
              <th scope="col">操作</th>
            </tr>
          </thead>
          <tbody>
            <tr v-for="user in list" :key="user.id">
              <td>{{ user.username }}</td>
              <td>
                <span class="row">
                  <UserAvatar :name="user.real_name" />
                  <span>
                    <span class="strong">{{ user.real_name }}</span><br>
                    <span class="small muted">{{ user.unit || '—' }}</span>
                  </span>
                </span>
              </td>
              <td><BaseTag :label="user.role_name" :variant="ROLE_TAG[user.role] ?? ''" /></td>
              <td>{{ maskPhone(user.phone) }}</td>
              <td><BaseTag :label="user.status_label" :variant="user.status === 1 ? 'good' : 'crit'" /></td>
              <td>
                <span class="ops">
                  <button type="button" class="btn btn-link btn-sm" @click="openEdit(user)">编辑</button>
                  <button
                    type="button"
                    class="btn btn-link btn-sm"
                    :class="{ danger: user.status === 1 }"
                    :disabled="busyId === user.id"
                    @click="toggleStatus(user)"
                  >
                    {{ user.status === 1 ? '禁用' : '启用' }}
                  </button>
                  <button type="button" class="btn btn-link btn-sm danger" @click="askDelete(user)">删除</button>
                </span>
              </td>
            </tr>
          </tbody>
        </table>
      </div>

      <div v-if="!loading && !loadError" class="pager">
        <span>共 {{ formatCount(count) }} 个账号</span>
        <BasePagination :page="page" :page-size="PAGE_SIZE" :total="count" @change="changePage" />
      </div>
    </section>

    <UserFormDialog :open="editor.open" :user="editor.user" :roles="roles" @close="closeEditor" @saved="onSaved" />
    <ConfirmDialog
      :open="Boolean(deleteTarget)"
      title="删除用户"
      :message="deleteMessage"
      confirm-text="删除"
      danger
      :loading="deleting"
      :error="deleteError"
      @confirm="confirmDelete"
      @cancel="cancelDelete"
    />
  </div>
</template>
