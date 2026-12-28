<script setup>
// 公告详情（只读）：在首页的公告列表里点标题打开。公开接口只给已发布的公告。
import { computed, ref, watch } from 'vue'
import { noticeApi } from '@/api/notice'
import BaseDialog from './base_dialog.vue'
import Icon from './base_icon.vue'
import NoticeContent from './notice_content.vue'

const props = defineProps({
  open: { type: Boolean, default: false },
  // 要查看的公告（列表项，带编号）；关闭时为 null
  notice: { type: Object, default: null },
})
const emit = defineEmits(['close'])

const detail = ref(null)
const loading = ref(false)
const loadError = ref('')
// 请求序号：连续点开不同的公告时只采用最后一次请求的结果
let request = 0

// 详情还没取到时先用列表项的标题
const title = computed(() => detail.value?.title || props.notice?.title || '公告详情')

async function load() {
  const current = ++request
  const id = props.notice?.id
  detail.value = null
  loadError.value = ''
  if (!id) return
  loading.value = true
  try {
    const { data } = await noticeApi.detail(id)
    // 期间又点开了别的公告：丢弃这次过期的响应
    if (current !== request) return
    detail.value = data
  } catch (error) {
    if (current !== request) return
    loadError.value = error.message
  } finally {
    if (current === request) loading.value = false
  }
}

watch(
  () => [props.open, props.notice?.id],
  ([isOpen]) => {
    if (isOpen) load()
  },
  { immediate: true },
)
</script>

<template>
  <BaseDialog :open="open" :title="title" @close="emit('close')">
    <div v-if="loading" class="state" role="status">
      <span class="spinner" aria-hidden="true"></span>加载中…
    </div>
    <div v-else-if="loadError" class="state">
      <Icon name="refresh" />
      <div class="state-title">公告加载失败</div>
      <p>{{ loadError }}</p>
      <button type="button" class="btn" @click="load">重试</button>
    </div>
    <NoticeContent v-else-if="detail" :notice="detail" />

    <template #footer>
      <button type="button" class="btn" data-autofocus @click="emit('close')">关闭</button>
    </template>
  </BaseDialog>
</template>
