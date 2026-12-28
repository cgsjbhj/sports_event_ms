// 页面上「导出」按钮共用的流程：取文件、保存、提示。
// exporting 表示正在导出，按钮据此禁用并显示「导出中…」。
import { ref } from 'vue'
import { saveBlob } from '@/api/export'
import { toast } from '@/components/toast'

export function useExport() {
  const exporting = ref(false)

  /**
   * @param {(params: object) => Promise<{blob: Blob, fileName: string}>} fetchFile 导出接口（api/export.js 里的函数）
   * @param {object} params 筛选条件；接口要求先选定赛事，由调用方保证
   * @param {string} doneMessage 导出成功的提示
   * @returns {Promise<boolean>} 是否导出成功
   */
  async function runExport(fetchFile, params, doneMessage) {
    if (exporting.value) return false
    exporting.value = true
    try {
      const { blob, fileName } = await fetchFile(params)
      saveBlob(blob, fileName)
      toast.success(doneMessage)
      return true
    } catch (error) {
      // 网络错误的提示已由请求封装统一给出；404：所选赛事已不存在
      if (!error.network) toast.error(error.message)
      return false
    } finally {
      exporting.value = false
    }
  }

  return { exporting, runExport }
}
