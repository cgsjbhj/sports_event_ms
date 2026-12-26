<script setup>
// 头像：取姓名末两个字（原型 admin_users.html 的做法）
import { computed } from 'vue'

const props = defineProps({
  name: { type: String, default: '' },
})

const initials = computed(() => (props.name || '').trim().slice(-2) || '？')
</script>

<template>
  <span class="avatar" aria-hidden="true">{{ initials }}</span>
</template>
