// 退出登录的统一流程：先通知服务端把 Token 加入黑名单，再清除本地登录态并回到登录页。
import { toast } from '@/components/toast'
import { useAuthStore } from '@/stores/auth_store'
import { currentRouter } from '@/utils/router_holder'

export async function logoutAndRedirect() {
  await useAuthStore().logout()
  toast.info('已退出登录')
  currentRouter().push({ name: 'login' })
}
