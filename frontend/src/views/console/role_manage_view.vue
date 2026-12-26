<script setup>
// 角色权限设置（RBAC）：权限清单按模块分组，每个权限一行，为可配置的角色勾选；
// 固定拥有全部权限的角色（管理员）单独说明、不可修改。
// 保存时对改动过的角色各调一次 PUT /roles/{code}/permissions，成功后提示并重新拉取 /roles。
import { computed, onMounted, reactive, ref } from 'vue'

import { roleApi } from '@/api/role'
import Icon from '@/components/base_icon.vue'
import { toast } from '@/components/toast'

const permissions = ref([])
const roles = ref([])
const loading = ref(false)
const loadError = ref('')
const saving = ref(false)
const saveErrors = ref([])

// 各角色的勾选草稿：{ [角色编码]: Set<权限码> }
const draft = reactive({})

const configurableRoles = computed(() => roles.value.filter((role) => !role.fixed))
const fixedRoles = computed(() => roles.value.filter((role) => role.fixed))
const fixedNotice = computed(() =>
  fixedRoles.value.length ? `${fixedRoles.value.map((role) => role.name).join('、')}固定拥有全部权限，不可修改。` : '',
)

// 权限按模块分组；模块顺序按 sort_order 首次出现的顺序
const groups = computed(() => {
  const map = new Map()
  for (const permission of permissions.value) {
    if (!map.has(permission.module)) map.set(permission.module, [])
    map.get(permission.module).push(permission)
  }
  return Array.from(map, ([module, items]) => ({ module, items }))
})

function sameSet(a, b) {
  return a.size === b.size && [...a].every((item) => b.has(item))
}

const dirtyRoles = computed(() =>
  configurableRoles.value.filter(
    (role) => draft[role.code] && !sameSet(draft[role.code], new Set(role.permissions)),
  ),
)
const summary = computed(() =>
  configurableRoles.value.map((role) => `${role.name} ${draft[role.code]?.size ?? 0} 项`).join(' · '),
)

// 用服务端的角色数据重置草稿
function applyRoles(list) {
  roles.value = list
  for (const role of list) draft[role.code] = new Set(role.permissions)
}

async function load() {
  loading.value = true
  loadError.value = ''
  saveErrors.value = []
  try {
    const [permissionRes, roleRes] = await Promise.all([roleApi.listPermissions(), roleApi.list()])
    permissions.value = [...permissionRes.data].sort(
      (a, b) => (a.sort_order ?? 0) - (b.sort_order ?? 0) || a.id - b.id,
    )
    applyRoles(roleRes.data)
  } catch (error) {
    loadError.value = error.message
  } finally {
    loading.value = false
  }
}

function toggle(roleCode, code, checked) {
  const set = draft[roleCode]
  if (!set) return
  if (checked) set.add(code)
  else set.delete(code)
}

function discard() {
  applyRoles(roles.value)
  saveErrors.value = []
}

async function save() {
  saving.value = true
  saveErrors.value = []
  const failures = []
  for (const role of dirtyRoles.value) {
    try {
      await roleApi.updatePermissions(role.code, [...draft[role.code]])
    } catch (error) {
      // 409：固定角色不可修改；400：含未知权限码
      failures.push(`${role.name}：${error.message}`)
    }
  }
  saving.value = false
  if (failures.length) {
    saveErrors.value = failures
    return
  }
  toast.success('保存成功')
  await load()
}

onMounted(load)
</script>

<template>
  <div>
    <div class="page-head">
      <div>
        <h1>角色权限设置</h1>
        <p>为裁判、运动员等角色勾选可用功能，保存后立即生效</p>
      </div>
      <div class="page-actions">
        <button v-if="dirtyRoles.length" type="button" class="btn" :disabled="saving" @click="discard">
          放弃修改
        </button>
        <button type="button" class="btn btn-primary" :disabled="!dirtyRoles.length || saving" @click="save">
          {{ saving ? '保存中…' : '保存' }}
        </button>
      </div>
    </div>

    <div v-if="fixedNotice" class="alert mb16">
      <Icon name="shield" small />
      <span>{{ fixedNotice }}</span>
    </div>
    <div v-if="saveErrors.length" class="form-alert" role="alert">
      <ul><li v-for="message in saveErrors" :key="message">{{ message }}</li></ul>
    </div>

    <section class="card">
      <div class="card-head">
        <div>
          <div class="card-title">权限清单</div>
          <div class="card-sub">按模块分组；勾选表示该角色可以使用对应功能</div>
        </div>
        <span v-if="loading" class="row small muted" role="status">
          <span class="spinner spinner-sm" aria-hidden="true"></span>加载中…
        </span>
        <div v-else></div>
      </div>

      <div v-if="loading && !permissions.length" class="state" role="status">
        <span class="spinner" aria-hidden="true"></span>加载中…
      </div>
      <div v-else-if="loadError" class="state">
        <Icon name="refresh" />
        <div class="state-title">加载失败</div>
        <p>{{ loadError }}</p>
        <button type="button" class="btn" @click="load">重试</button>
      </div>
      <div v-else-if="!permissions.length" class="state">
        <Icon name="lock" />
        <div class="state-title">暂无权限项</div>
      </div>
      <div v-else class="table-wrap" :aria-busy="loading">
        <table class="tbl">
          <thead>
            <tr>
              <th scope="col">权限</th>
              <th v-for="role in configurableRoles" :key="role.code" scope="col" class="center">{{ role.name }}</th>
            </tr>
          </thead>
          <tbody>
            <template v-for="group in groups" :key="group.module">
              <tr class="group">
                <th :colspan="configurableRoles.length + 1" scope="rowgroup">{{ group.module }}</th>
              </tr>
              <tr v-for="permission in group.items" :key="permission.code">
                <td>
                  <span class="strong">{{ permission.name }}</span><br>
                  <span class="small muted">{{ permission.code }}</span>
                </td>
                <td v-for="role in configurableRoles" :key="role.code" class="center">
                  <input
                    type="checkbox"
                    class="check-input"
                    :checked="draft[role.code]?.has(permission.code)"
                    :aria-label="`${role.name}：${permission.name}`"
                    @change="toggle(role.code, permission.code, $event.target.checked)"
                  >
                </td>
              </tr>
            </template>
          </tbody>
        </table>
      </div>

      <div v-if="!loading && !loadError" class="pager">
        <span>{{ summary }}</span>
        <span v-if="dirtyRoles.length">{{ dirtyRoles.map((role) => role.name).join('、') }}有未保存的修改</span>
      </div>
    </section>
  </div>
</template>
