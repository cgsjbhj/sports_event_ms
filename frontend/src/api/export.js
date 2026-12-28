// 数据导出接口（产品方案 6.2 节「数据导出」）。导出成功时响应体是文件本身，不走统一的 JSON 响应体。
// 三个导出接口都需要权限 export.data，都按赛事导出（event_id 必填），可再按项目缩小范围。
import request from '@/utils/request'

/** 三个导出接口共用的取文件：返回 {blob, fileName}；出错时与别的接口一样抛 ApiError */
async function fetchFile(path, params, fallbackName) {
  const response = await request.get(path, { params, responseType: 'blob' })
  return { blob: response.data, fileName: fileNameFrom(response.headers, fallbackName) }
}

/**
 * 导出报名表（F-22）：可再按审核状态（status）缩小范围。
 */
export function exportRegistrations(params) {
  return fetchFile('/exports/registrations', params, '报名表.xlsx')
}

/**
 * 导出赛程表（F-23）：未发布的赛程也在内；可再按比赛日（date，YYYY-MM-DD）缩小范围。
 */
export function exportSchedules(params) {
  return fetchFile('/exports/schedules', params, '赛程表.xlsx')
}

/**
 * 导出成绩表（F-19）：一行一名运动员。不传 status 时导出已提交的（待发布与已发布）；
 * 指定 status 时只导出该状态的（录入中、待发布、已发布、已撤回）。
 */
export function exportResults(params) {
  return fetchFile('/exports/results', params, '成绩表.xlsx')
}

/** 从响应头 Content-Disposition 里取文件名：优先用 UTF-8 编码的中文名，没有时退回 ASCII 备选名 */
function fileNameFrom(headers, fallbackName) {
  const disposition = headers?.['content-disposition'] || ''
  const utf8 = /filename\*=UTF-8''([^;]+)/i.exec(disposition)
  if (utf8) {
    try {
      return decodeURIComponent(utf8[1])
    } catch {
      // 编码不合法时退回备选名
    }
  }
  const ascii = /filename="?([^";]+)"?/i.exec(disposition)
  return ascii ? ascii[1] : fallbackName
}

/** 把 Blob 保存成文件（浏览器端触发下载） */
export function saveBlob(blob, fileName) {
  const url = URL.createObjectURL(blob)
  const link = document.createElement('a')
  link.href = url
  link.download = fileName
  document.body.appendChild(link)
  link.click()
  link.remove()
  // 不能点完就释放地址：下载还没真正开始时地址失效，下载会被取消。过一会儿再释放
  setTimeout(() => URL.revokeObjectURL(url), REVOKE_DELAY)
}

const REVOKE_DELAY = 60_000
