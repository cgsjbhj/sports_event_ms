// 路由表与权限守卫（产品方案 3.4 节「页面权限」）。
// 每条路由用 meta 声明访问要求：
//   public    观众可访问；
//   guestOnly 公开页面里只给未登录用户的（登录、注册），已登录访问时回本人首页；
//   roles     允许进入的角色数组（进哪套界面由角色决定：管理员首页、裁判工作台）；
//   permission 进入页面所需的权限码（界面里能做什么由权限决定）。
// 未登录访问需登录的页面 → 跳 /login 并带 redirect；已登录但角色或权限不符 → 回本人首页并提示「无权访问」。
import { createRouter, createWebHistory } from 'vue-router'

import ConsoleLayout from '@/layouts/console_layout.vue'
import PortalLayout from '@/layouts/portal_layout.vue'
import { toast } from '@/components/toast'
import { useAuthStore } from '@/stores/auth_store'
import { PERMISSION } from '@/utils/permissions'

const router = createRouter({
  history: createWebHistory(import.meta.env.BASE_URL),
  routes: [
    {
      path: '/login',
      name: 'login',
      component: () => import('@/views/portal/login_view.vue'),
      meta: { public: true, guestOnly: true, title: '登录' },
    },
    {
      path: '/register',
      name: 'register',
      component: () => import('@/views/portal/register_view.vue'),
      meta: { public: true, guestOnly: true, title: '注册' },
    },
    {
      path: '/',
      component: PortalLayout,
      children: [
        {
          path: '',
          name: 'portal-home',
          component: () => import('@/views/portal/home_view.vue'),
          meta: { public: true, title: '首页' },
        },
        {
          path: 'events',
          name: 'event-center',
          component: () => import('@/views/portal/event_center_view.vue'),
          meta: { public: true, title: '赛事中心' },
        },
        {
          path: 'registration',
          name: 'registration',
          component: () => import('@/views/portal/registration_view.vue'),
          meta: { permission: PERMISSION.REGISTRATION_SUBMIT, title: '在线报名' },
        },
        {
          path: 'schedules/my',
          name: 'my-schedule',
          component: () => import('@/views/portal/my_schedule_view.vue'),
          meta: { permission: PERMISSION.SCHEDULE_QUERY_MINE, title: '我的赛程' },
        },
        {
          // 观众也能查已发布的成绩；登录的运动员另看自己的成绩与名次
          path: 'results',
          name: 'results-query',
          component: () => import('@/views/portal/results_query_view.vue'),
          meta: { public: true, title: '成绩查询' },
        },
      ],
    },
    {
      path: '/console',
      component: ConsoleLayout,
      children: [
        {
          path: '',
          name: 'admin-home',
          component: () => import('@/views/console/admin_home_view.vue'),
          meta: { roles: ['admin'], title: '首页' },
        },
        {
          path: 'judge',
          name: 'judge-console',
          component: () => import('@/views/console/judge_console_view.vue'),
          meta: { roles: ['judge'], title: '裁判工作台' },
        },
        {
          // 从裁判工作台的执裁赛程进入；地址里的 id 是赛程编号
          path: 'judge/results/:id',
          name: 'score-entry',
          component: () => import('@/views/console/score_entry_view.vue'),
          meta: { permission: PERMISSION.RESULT_ENTER, title: '成绩录入' },
        },
        {
          path: 'users',
          name: 'user-manage',
          component: () => import('@/views/console/user_manage_view.vue'),
          meta: { permission: PERMISSION.USER_MANAGE, title: '用户管理' },
        },
        {
          path: 'roles',
          name: 'role-manage',
          component: () => import('@/views/console/role_manage_view.vue'),
          meta: { permission: PERMISSION.ROLE_MANAGE, title: '角色权限设置' },
        },
        {
          path: 'events',
          name: 'event-manage',
          component: () => import('@/views/console/event_manage_view.vue'),
          meta: { permission: PERMISSION.EVENT_MANAGE, title: '赛事管理' },
        },
        {
          path: 'registrations',
          name: 'registration-review',
          component: () => import('@/views/console/registration_review_view.vue'),
          meta: { permission: PERMISSION.REGISTRATION_REVIEW, title: '报名审核' },
        },
        {
          path: 'schedules',
          name: 'schedule-arrange',
          component: () => import('@/views/console/schedule_arrange_view.vue'),
          meta: { permission: PERMISSION.SCHEDULE_ARRANGE, title: '赛程编排' },
        },
        {
          path: 'results',
          name: 'result-manage',
          component: () => import('@/views/console/result_manage_view.vue'),
          meta: { permission: PERMISSION.RESULT_PUBLISH, title: '成绩管理' },
        },
        {
          path: 'notices',
          name: 'notice-manage',
          component: () => import('@/views/console/notice_manage_view.vue'),
          meta: { permission: PERMISSION.NOTICE_MANAGE, title: '公告管理' },
        },
      ],
    },
    {
      path: '/:pathMatch(.*)*',
      component: PortalLayout,
      children: [
        {
          path: '',
          name: 'not-found',
          component: () => import('@/views/not_found_view.vue'),
          meta: { public: true, title: '页面不存在' },
        },
      ],
    },
  ],
  scrollBehavior() {
    return { top: 0 }
  },
})

router.beforeEach(async (to) => {
  const auth = useAuthStore()
  // 首次导航前先用 /auth/me 校验本地 Token，拿到最新的角色与权限
  await auth.ensureLoaded()

  if (to.meta.public) {
    if (auth.isAuthenticated && to.meta.guestOnly) return auth.homePath
    return true
  }
  if (!auth.isAuthenticated) {
    return { name: 'login', query: { redirect: to.fullPath } }
  }
  const allowed = !to.meta.roles || auth.hasRole(...to.meta.roles)
  const permitted = !to.meta.permission || auth.hasPermission(to.meta.permission)
  if (!allowed || !permitted) {
    toast.info('无权访问')
    return auth.homePath
  }
  return true
})

router.afterEach((to) => {
  document.title = to.meta.title ? `${to.meta.title} · 体育赛事管理系统` : '体育赛事管理系统'
})

export default router
