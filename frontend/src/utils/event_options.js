// 赛事与比赛项目的下拉选项，供各页面的筛选条共用（报名审核、我的赛程、成绩查询、赛程编排、成绩管理）。
// 赛事一次取前 100 场；所选赛事的比赛项目随赛事切换而取。
import { computed, onMounted, ref, watch } from 'vue'
import { eventApi } from '@/api/event'
import { toast } from '@/components/toast'

// 赛事下拉一次取完：接口的每页上限是 100
const EVENT_PAGE_SIZE = 100

/**
 * @param {() => number|string} eventId 返回当前选中的赛事编号的函数；空串或 0 表示没有选
 * @param {() => void} [onEventChange] 选中的赛事变化时调用：调用方借此清空已选的项目
 * @returns {{
 *   events: import('vue').Ref<Array>,
 *   eventOptions: import('vue').ComputedRef<Array>,
 *   itemOptions: import('vue').Ref<Array>,
 *   loaded: import('vue').Ref<boolean>,
 * }}
 *   events 是取回的赛事（至多 100 场）；eventOptions 另含预设的、不在前 100 场里的那场赛事，
 *   保证下拉框有选中项；itemOptions 是所选赛事的比赛项目，没有选赛事时为空。
 *   loaded 表示赛事列表已经取过一次（取到或取失败），页面据此区分「加载中」与「没有赛事」。
 */
export function useEventOptions(eventId, onEventChange) {
  const events = ref([])
  // 地址栏或预设的赛事不在下拉的前 100 场里时，用它的详情补一个选项
  const extraEvent = ref(null)
  const itemOptions = ref([])
  const loaded = ref(false)

  const eventOptions = computed(() =>
    extraEvent.value && !events.value.some((event) => event.id === extraEvent.value.id)
      ? [extraEvent.value, ...events.value]
      : events.value,
  )

  // 请求序号：快速切换赛事时只采用最后一次请求的结果
  let itemsRequest = 0

  async function loadEvents() {
    try {
      const { data } = await eventApi.list({ page_size: EVENT_PAGE_SIZE })
      events.value = data.results
    } catch (error) {
      // 赛事取不到时页面仍可用，只是不能按赛事筛选
      events.value = []
      toast.error(`赛事列表加载失败：${error.message}`)
    } finally {
      loaded.value = true
    }
  }

  /** 取所选赛事的比赛项目；中途又换了赛事时，这次的结果作废 */
  async function loadItems() {
    const id = eventId()
    const request = ++itemsRequest
    itemOptions.value = []
    onEventChange?.()
    if (!id) return
    try {
      const { data } = await eventApi.detail(id)
      if (request !== itemsRequest) return
      itemOptions.value = data.items
      extraEvent.value = { id: data.id, name: data.name }
    } catch (error) {
      if (request !== itemsRequest) return
      // 项目取不到时下拉为空，列表仍可按赛事筛选
      toast.error(`比赛项目加载失败：${error.message}`)
    }
  }

  watch(eventId, loadItems, { immediate: true })
  onMounted(loadEvents)

  return { events, eventOptions, itemOptions, loaded }
}
