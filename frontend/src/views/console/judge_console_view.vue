<script setup>
// 裁判工作台：本阶段只有外壳与欢迎区；执裁概况与我的执裁赛程属于后续阶段。
import { computed } from 'vue'

import Icon from '@/components/base_icon.vue'
import { useAuthStore } from '@/stores/auth_store'
import { formatDateWithWeekday } from '@/utils/format'

const auth = useAuthStore()
const user = computed(() => auth.user)
const today = formatDateWithWeekday()
</script>

<template>
  <div>
    <div class="page-head">
      <div>
        <h1>裁判工作台</h1>
        <p>{{ user?.real_name }} · {{ user?.role_name }} · {{ today }}</p>
      </div>
      <div class="page-actions"></div>
    </div>

    <div class="alert">
      <Icon name="play" small />
      <span><b>裁判端</b>　查看执裁赛程，录入并提交比赛成绩。执裁安排发布后在此查看。</span>
    </div>

    <section class="card mt16">
      <div class="card-head">
        <div><div class="card-title">当前账号</div><div class="card-sub">登录身份</div></div>
        <div></div>
      </div>
      <div class="card-body">
        <dl class="kv">
          <dt>姓名</dt><dd>{{ user?.real_name }}</dd>
          <dt>角色</dt><dd>{{ user?.role_name }}</dd>
          <dt>用户名</dt><dd>{{ user?.username }}</dd>
          <dt>学号</dt><dd>{{ user?.student_no || '—' }}</dd>
          <dt>学院 / 单位</dt><dd>{{ user?.unit || '—' }}</dd>
          <dt>联系电话</dt><dd>{{ user?.phone || '—' }}</dd>
        </dl>
      </div>
    </section>
  </div>
</template>
