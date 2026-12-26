<script setup>
// 分页控件：上一页 / 页码 / 下一页。页数按 total 与 pageSize 计算，
// 不使用接口返回的 next / previous 相对地址（两者表示同一件事，用页码更便于与筛选条件组合）。
import { computed } from 'vue'

const props = defineProps({
  page: { type: Number, required: true },
  pageSize: { type: Number, required: true },
  total: { type: Number, required: true },
})
const emit = defineEmits(['change'])

const pageCount = computed(() => Math.max(1, Math.ceil(props.total / props.pageSize)))

// 页码列表：首末页固定，当前页前后各一页，其余用省略号
const items = computed(() => {
  const pages = pageCount.value
  const current = props.page
  if (pages <= 7) return Array.from({ length: pages }, (_, i) => i + 1)
  const list = [1]
  const start = Math.max(2, current - 1)
  const end = Math.min(pages - 1, current + 1)
  if (start > 2) list.push('…')
  for (let p = start; p <= end; p++) list.push(p)
  if (end < pages - 1) list.push('…')
  list.push(pages)
  return list
})

function go(page) {
  if (page < 1 || page > pageCount.value || page === props.page) return
  emit('change', page)
}
</script>

<template>
  <nav v-if="pageCount > 1" class="pager-btns" aria-label="分页">
    <button type="button" class="pager-btn" :disabled="page <= 1" @click="go(page - 1)">上一页</button>
    <template v-for="(item, index) in items" :key="`${item}-${index}`">
      <span v-if="item === '…'" class="pager-ellipsis" aria-hidden="true">…</span>
      <button
        v-else
        type="button"
        class="pager-btn"
        :class="{ on: item === page }"
        :aria-current="item === page ? 'page' : undefined"
        @click="go(item)"
      >
        {{ item }}
      </button>
    </template>
    <button type="button" class="pager-btn" :disabled="page >= pageCount" @click="go(page + 1)">
      下一页
    </button>
  </nav>
</template>
