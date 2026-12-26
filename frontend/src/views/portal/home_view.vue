<script setup>
// 门户首页：本阶段只有欢迎区（横幅 + 当前用户与角色说明）。
// 赛事横幅、赛程速览、公告等属于后续阶段。
import { computed } from 'vue'
import { RouterLink } from 'vue-router'

import Icon from '@/components/base_icon.vue'
import { useAuthStore } from '@/stores/auth_store'

const auth = useAuthStore()
const user = computed(() => auth.user)

const INTRO = '面向校园与群众性体育赛事，为管理员、裁判、运动员提供统一的线上工作平台，替代表格与纸质登记。'
const ROLE_TEXT = {
  athlete: '运动员：在线报名、查询个人赛程与成绩、查看公告。',
  judge: '裁判：查看执裁赛程，录入并提交比赛成绩。',
  admin: '管理员：维护赛事、审核报名、编排赛程、发布成绩、管理用户与公告。',
}
const features = ['在线报名与审核', '赛程编排与查询', '成绩自动排名', '公告及时通知']

const description = computed(() => (user.value ? ROLE_TEXT[user.value.role] || '' : INTRO))
</script>

<template>
  <div>
    <section class="hero">
      <div class="hero-main">
        <h1>{{ user ? `${user.real_name}，欢迎回来` : '欢迎使用体育赛事管理系统' }}</h1>
        <p>{{ description }}</p>
        <div v-if="user" class="hero-chips">
          <span>角色：{{ user.role_name }}</span>
          <span v-if="user.student_no">学号：{{ user.student_no }}</span>
          <span v-if="user.unit">{{ user.unit }}</span>
        </div>
      </div>
      <div v-if="!user" class="hero-cta">
        <RouterLink class="btn btn-invert" :to="{ name: 'login' }">登录</RouterLink>
        <RouterLink class="btn btn-dark" :to="{ name: 'register' }">注册运动员账号</RouterLink>
      </div>
      <div v-else-if="user.role !== 'athlete'" class="hero-cta">
        <RouterLink class="btn btn-invert" :to="auth.homePath">
          <Icon name="arrow" small />进入{{ user.role_name }}工作台
        </RouterLink>
      </div>
    </section>

    <div class="grid">
      <section v-if="user" class="card col-6">
        <div class="card-head">
          <div><div class="card-title">我的账号</div><div class="card-sub">登录身份</div></div>
          <div></div>
        </div>
        <div class="card-body">
          <dl class="kv">
            <dt>姓名</dt><dd>{{ user.real_name }}</dd>
            <dt>角色</dt><dd>{{ user.role_name }}</dd>
            <dt>用户名</dt><dd>{{ user.username }}</dd>
            <dt>学号</dt><dd>{{ user.student_no || '—' }}</dd>
            <dt>学院 / 单位</dt><dd>{{ user.unit || '—' }}</dd>
            <dt>联系电话</dt><dd>{{ user.phone || '—' }}</dd>
          </dl>
        </div>
      </section>
      <section class="card col-6">
        <div class="card-head">
          <div><div class="card-title">系统功能</div><div class="card-sub">赛事报名、赛程编排、成绩发布，一站式在线完成</div></div>
          <div></div>
        </div>
        <ul class="list tips">
          <li v-for="item in features" :key="item"><Icon name="check" small />{{ item }}</li>
        </ul>
      </section>
    </div>
  </div>
</template>
