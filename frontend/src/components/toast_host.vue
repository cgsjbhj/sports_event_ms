<script setup>
// toast 的渲染宿主，挂在 app.vue 根部；样式见 styles/feedback.css
import { dismissToast, toastState } from './toast'
import Icon from './base_icon.vue'
</script>

<template>
  <Teleport to="body">
    <div class="toasts" aria-live="polite" aria-label="通知">
      <TransitionGroup name="toast">
        <div v-for="item in toastState.items" :key="item.id" class="toast" :class="`toast-${item.type}`">
          <span class="toast-text">{{ item.message }}</span>
          <button type="button" class="icon-btn" aria-label="关闭通知" @click="dismissToast(item.id)">
            <Icon name="x" small />
          </button>
        </div>
      </TransitionGroup>
    </div>
  </Teleport>
</template>
