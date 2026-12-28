// 公告接口（产品方案 6.2 节「公告」）。
// 列表与详情是公开接口，只给出已发布的公告，置顶的在前；新增、修改、删除需要权限 notice.manage。
import request from '@/utils/request'

export const noticeApi = {
  /**
   * 公告列表（公开）：data = {count, next, previous, results}，置顶的在前，其余按发布时间倒序。
   * 每项带 id、title、event_id、event_name、is_top（1 置顶 / 0 不置顶）、status、published_at、created_at，不带正文。
   * params: page / page_size。带公告管理权限的用户加 scope=all 时连同草稿一起返回，草稿排在最后（公告管理页用）。
   */
  list(params) {
    return request.get('/notices', { params })
  },
  /**
   * 公告详情：data = 列表项 + content（正文，纯文本，保留换行）+ updated_at（最后修改时间）+ publisher_name（发布人姓名）。
   * 草稿只有公告管理权限能看，其余请求返回 404。
   */
  detail(id) {
    return request.get(`/notices/${id}`)
  },
  /**
   * 新增公告：payload = {title, content, event_id（关联赛事的编号，不关联传 null 或不传）, is_top, status}。
   * status 为「已发布」即为发布，服务端记下发布时间；不传时为草稿。data = 公告详情（HTTP 201）。
   */
  create(payload) {
    return request.post('/notices', payload)
  },
  /**
   * 修改公告（整体替换，payload 同上）。已发布的公告保存后仍是已发布、发布时间不变；
   * 草稿传「已发布」即发布。data = 公告详情。
   */
  update(id, payload) {
    return request.put(`/notices/${id}`, payload)
  },
  /** 删除公告（草稿与已发布的都能删） */
  remove(id) {
    return request.delete(`/notices/${id}`)
  },
}
