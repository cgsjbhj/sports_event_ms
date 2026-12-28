<script setup>
// 「全部公告」对话框：分页列出已发布的公告，点一行就地展开正文。
// 列表项不带正文，展开时才取详情；同一时刻只展开一条，翻页时收起。
import { ref, watch } from 'vue'
import { noticeApi } from '@/api/notice'
import BaseDialog from './base_dialog.vue'
import BasePagination from './base_pagination.vue'
import BaseTag from './base_tag.vue'
import Icon from './base_icon.vue'
import NoticeContent from './notice_content.vue'
import { formatCount, formatDateTime } from '@/utils/format'

const PAGE_SIZE = 10

const props = defineProps({
  open: { type: Boolean, default: false },
})
const emit = defineEmits(['close'])

// ---- 公告列表 ----
const rows = ref([])
const count = ref(0)
const page = ref(1)
const loading = ref(false)
const loadError = ref('')
// 请求序号：快速翻页时只采用最后一次请求的结果
let listRequest = 0

// 展开的那一条 {id, detail, loading, error}；没有展开的为 null
const expanded = ref(null)
// 请求序号：连着点不同的行时只采用最后一次请求的结果
let detailRequest = 0

async function load() {
  const request = ++listRequest
  loading.value = true
  loadError.value = ''
  // 列表要换掉：原来展开的那一条收起
  collapse()
  try {
    const { data } = await noticeApi.list({ page: page.value, page_size: PAGE_SIZE })
    // 期间又翻过页：丢弃这次过期的响应
    if (request !== listRequest) return
    rows.value = data.results
    count.value = data.count
  } catch (error) {
    if (request !== listRequest) return
    // 公告变少后当前页可能已经不存在：回到第一页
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

function changePage(next) {
  page.value = next
  load()
}

// ---- 展开正文 ----

/** 收起展开的那一条，并作废还在路上的详情请求 */
function collapse() {
  detailRequest += 1
  expanded.value = null
}

async function loadDetail() {
  const current = expanded.value
  if (!current) return
  const request = ++detailRequest
  current.loading = true
  current.error = ''
  try {
    const { data } = await noticeApi.detail(current.id)
    // 期间又点了别的行：丢弃这次过期的响应
    if (request !== detailRequest) return
    current.detail = data
  } catch (error) {
    if (request !== detailRequest) return
    current.error = error.message
  } finally {
    if (request === detailRequest) current.loading = false
  }
}

/** 点一行：已展开的收起，其余的展开这一条 */
function toggle(row) {
  if (expanded.value?.id === row.id) {
    collapse()
    return
  }
  // 先作废上一条的请求，再记下新展开的那一条
  detailRequest += 1
  expanded.value = { id: row.id, detail: null, loading: true, error: '' }
  loadDetail()
}

// 每次打开都从第一页重新取：这期间公告有增减
watch(
  () => props.open,
  (open) => {
    if (!open) {
      // 关掉时作废还在路上的请求，下次打开重新取
      listRequest += 1
      collapse()
      return
    }
    page.value = 1
    load()
  },
)
</script>

<template>
  <BaseDialog :open="open" title="全部公告" @close="emit('close')">
    <div v-if="loading && !rows.length" class="state" role="status">
      <span class="spinner" aria-hidden="true"></span>加载中…
    </div>
    <div v-else-if="loadError" class="state">
      <Icon name="refresh" />
      <div class="state-title">公告加载失败</div>
      <p>{{ loadError }}</p>
      <button type="button" class="btn" @click="load">重试</button>
    </div>
    <div v-else-if="!rows.length" class="state">
      <Icon name="megaphone" />
      <div class="state-title">还没有公告</div>
      <p>管理员发布公告后会显示在这里。</p>
    </div>

    <template v-else>
      <ul class="list notice-list" :aria-busy="loading">
        <li v-for="row in rows" :key="row.id">
          <button
            type="button"
            class="notice-item"
            :aria-expanded="expanded?.id === row.id ? 'true' : 'false'"
            @click="toggle(row)"
          >
            <span class="notice-title">
              <BaseTag v-if="row.is_top === 1" label="置顶" variant="brand" />
              <span class="notice-heading">{{ row.title }}</span>
            </span>
            <span class="row small muted notice-side">
              <span class="num">{{ formatDateTime(row.published_at) }}</span>
              <span class="notice-toggle">{{ expanded?.id === row.id ? '收起' : '查看全文' }}</span>
            </span>
          </button>

          <div v-if="expanded?.id === row.id" class="notice-expanded">
            <div v-if="expanded.loading" class="row small muted" role="status">
              <span class="spinner spinner-sm" aria-hidden="true"></span>加载中…
            </div>
            <p v-else-if="expanded.error" class="field-error">
              {{ expanded.error }}
              <button type="button" class="btn btn-link btn-sm" @click="loadDetail">重试</button>
            </p>
            <NoticeContent v-else-if="expanded.detail" :notice="expanded.detail" />
          </div>
        </li>
      </ul>

      <div v-if="!loading && !loadError" class="pager notice-pager">
        <span>共 {{ formatCount(count) }} 条</span>
        <BasePagination :page="page" :page-size="PAGE_SIZE" :total="count" @change="changePage" />
      </div>
    </template>

    <template #footer>
      <button type="button" class="btn" data-autofocus @click="emit('close')">关闭</button>
    </template>
  </BaseDialog>
</template>

<style scoped>
/* 原型样式表里没有的结构样式：只用已有的令牌，不新增颜色值。
   对话框的内容区自带内边距，列表行不再左右留白 */
.notice-list li {
  display: block;
  padding: 0;
}

.notice-item {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  justify-content: space-between;
  gap: 4px 12px;
  width: 100%;
  padding: 11px 0;
  border: 0;
  background: none;
  color: inherit;
  font: inherit;
  text-align: left;
  cursor: pointer;
}

.notice-item:hover .notice-heading {
  color: var(--brand-text);
  text-decoration: underline;
}

.notice-title {
  display: flex;
  align-items: center;
  gap: 6px;
  min-width: 0;
}

.notice-heading {
  overflow-wrap: anywhere;
}

.notice-side {
  flex: none;
  font-variant-numeric: tabular-nums;
}

.notice-toggle {
  color: var(--brand-text);
}

/* 展开的正文块：用卡片的圆角（前台主题下控件的圆角是胶囊形，用在这块上四角过圆） */
.notice-expanded {
  margin-bottom: 12px;
  padding: 12px 14px;
  border-radius: var(--r-card);
  background: var(--surface-2);
}

/* 列表重新加载时保留旧数据并淡化，禁止点击 */
.notice-list[aria-busy="true"] {
  opacity: 0.6;
  pointer-events: none;
}

.notice-pager {
  padding: 12px 0 0;
}
</style>
