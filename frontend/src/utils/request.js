// Axios 封装：统一响应体、Token 附加、401 处理与网络错误提示（产品方案 3.4 与 6.1 节）。
import axios from 'axios'
import { toast } from '@/components/toast'
import { useAuthStore } from '@/stores/auth_store'
import { currentRouter } from '@/utils/router_holder'

// 响应体里没有 message 时按 HTTP 状态码兜底
const FALLBACK_MESSAGES = {
  400: '提交的数据不正确',
  401: '请先登录',
  403: '无权限执行此操作',
  404: '访问的对象不存在',
  409: '操作失败',
  500: '服务器错误',
}

/** 接口返回的业务错误：code 与 message 取自响应体，data 为接口给出的详细数据（如字段校验信息） */
export class ApiError extends Error {
  constructor(code, message, data = null, { status, network = false } = {}) {
    super(message)
    this.name = 'ApiError'
    this.code = code
    this.data = data
    // HTTP 状态码；网络错误时没有
    this.status = status
    this.network = network
  }
}

const service = axios.create({
  baseURL: '/api/v1',
  timeout: 15000,
})

// 请求前附加 Token
service.interceptors.request.use((config) => {
  const token = useAuthStore().token
  if (token) config.headers.Authorization = `Bearer ${token}`
  return config
})

// 401：清除登录态并跳转登录页。请求配置里带 skipAuthRedirect 的由调用方自行处理
// （登录、注册接口自身的 401，以及应用启动时校验 Token 的 /auth/me）。
function handleUnauthorized(config, message) {
  if (config?.skipAuthRedirect) return
  const router = currentRouter()
  const auth = useAuthStore()
  const current = router.currentRoute.value
  auth.clear()
  if (current.name === 'login') return
  toast.info(message)
  router.push({ name: 'login', query: { redirect: current.fullPath } })
}

service.interceptors.response.use(
  // 成功：code === 0 时返回整个响应体，调用方自己取 data。
  // 取文件的请求（responseType 为 blob）没有统一响应体，原样返回 axios 的响应，带 headers
  (response) => {
    if (response.config.responseType === 'blob') return response
    const body = response.data
    if (body && typeof body === 'object' && body.code === 0) return body
    return Promise.reject(
      new ApiError(body?.code ?? response.status, body?.message || '响应格式异常', body?.data, {
        status: response.status,
      }),
    )
  },
  // 失败：HTTP 状态码与响应体里的 code 一致
  async (error) => {
    if (axios.isCancel(error)) return Promise.reject(error)
    if (!error.response) {
      if (!axios.isAxiosError(error)) {
        // 请求还没发出去就出了错（如请求数据无法序列化），是程序问题：把原始错误留在控制台便于排查
        console.error(error)
      }
      const message = error.code === 'ECONNABORTED' ? '请求超时，请稍后重试' : '网络连接失败，请检查网络后重试'
      toast.error(message)
      return Promise.reject(new ApiError(0, message, null, { network: true }))
    }
    const { status } = error.response
    // 取文件的请求出错时，统一的错误响应体被包成了 Blob，先读成对象
    const body = await readErrorBody(error.response.data)
    const hasBody = body && typeof body === 'object'
    const apiError = new ApiError(
      hasBody ? (body.code ?? status) : status,
      hasBody && body.message ? body.message : FALLBACK_MESSAGES[status] || `请求失败（${status}）`,
      hasBody ? (body.data ?? null) : null,
      { status },
    )
    if (status === 401) handleUnauthorized(error.config, apiError.message)
    return Promise.reject(apiError)
  },
)

// 取文件（responseType 为 blob）的请求出错时，响应体是 Blob 包着的统一响应体，读回对象才能取到提示
async function readErrorBody(data) {
  if (!(data instanceof Blob) || !data.type.includes('json')) return data
  try {
    return JSON.parse(await data.text())
  } catch {
    return null
  }
}

export default service
