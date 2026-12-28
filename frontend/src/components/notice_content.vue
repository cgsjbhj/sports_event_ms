<script setup>
// 公告正文（只读）：首页的公告详情对话框与「全部公告」里展开的公告共用。
// 正文按纯文本显示，保留录入时的换行。
import BaseTag from './base_tag.vue'
import { formatDateTime } from '@/utils/format'

defineProps({
  // 公告详情（GET /notices/{id} 的 data）
  notice: { type: Object, required: true },
})
</script>

<template>
  <div>
    <p class="small muted notice-meta">
      <span>发布于 {{ formatDateTime(notice.published_at) }}</span>
      <span v-if="notice.event_name">关联赛事：{{ notice.event_name }}</span>
      <BaseTag v-if="notice.is_top === 1" label="置顶" variant="brand" />
    </p>
    <div class="notice-text">{{ notice.content }}</div>
  </div>
</template>

<style scoped>
/* 原型样式表里没有的结构样式：只用已有的令牌，不新增颜色值 */
.notice-meta {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 4px 12px;
  margin-bottom: 12px;
}

.notice-text {
  line-height: 1.7;
  overflow-wrap: anywhere;
  white-space: pre-wrap;
}
</style>
