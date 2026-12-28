// 分页接口一次取完：个人名下的数据量很小（每个赛事最多报 2 个项目），取完后在页面里筛选、分组，
// 不必每换一个条件再请求一次。fetchPage 是 (params) => Promise，params 里带 page 与 page_size。
export async function fetchAll(fetchPage, { pageSize = 100, maxPages = 5 } = {}) {
  const rows = []
  for (let page = 1; page <= maxPages; page++) {
    const { data } = await fetchPage({ page, page_size: pageSize })
    rows.push(...data.results)
    if (!data.next) break
  }
  return rows
}
