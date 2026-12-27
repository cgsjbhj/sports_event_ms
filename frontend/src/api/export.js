// 数据导出接口（产品方案 6.2 节「数据导出」）。导出成功时响应体是文件本身，不走统一的 JSON 响应体。
import request from '@/utils/request'

const DEFAULT_FILE_NAME = '报名表.xlsx'

/**
 * 导出报名表（F-22，需要权限 export.data）：按赛事导出，可再按项目、审核状态缩小范围。
 * 返回 {blob, fileName}；出错时与别的接口一样抛 ApiError。
 */
export async function exportRegistrations(params) {
  const response = await request.get('/exports/registrations', { params, responseType: 'blob' })
  return { blob: response.data, fileName: fileNameFrom(response.headers) }
}

/** 从响应头 Content-Disposition 里取文件名：优先用 UTF-8 编码的中文名，没有时退回 ASCII 备选名 */
function fileNameFrom(headers) {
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
  return ascii ? ascii[1] : DEFAULT_FILE_NAME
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
