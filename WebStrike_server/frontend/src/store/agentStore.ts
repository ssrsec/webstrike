/**
 * Agent Store (Pinia)
 */
import { defineStore } from 'pinia'
import { ref, computed } from 'vue'
import { agentApi } from '../api/agent'
import type { AgentInfo } from '../types'

export const useAgentStore = defineStore('agent', () => {
  /** 当前列表页的条目（非全量） */
  const agents = ref<AgentInfo[]>([])
  const total = ref(0)
  const page = ref(1)
  const pageSize = ref(20)
  const loading = ref(false)
  const lastUpdate = ref(0)
  const cacheById = ref<Record<string, AgentInfo>>({})

  const onlineAgents = computed(() => agents.value.filter((a) => a.is_online))
  const offlineAgents = computed(() => agents.value.filter((a) => !a.is_online))

  function mergeIntoCache(list: AgentInfo[]) {
    const m = { ...cacheById.value }
    for (const a of list) m[a.agent_id] = a
    cacheById.value = m
  }

  const fetchAgentsPage = async (opts?: {
    page?: number
    page_size?: number
    online_only?: boolean
    offline_only?: boolean
    blocklist_only?: boolean
    q?: string
    sort?: string
    order?: string
  }) => {
    loading.value = true
    try {
      const p = await agentApi.getAgentsPage({
        page: opts?.page ?? page.value,
        page_size: opts?.page_size ?? pageSize.value,
        online_only: opts?.online_only,
        offline_only: opts?.offline_only,
        blocklist_only: opts?.blocklist_only,
        q: opts?.q,
        sort: opts?.sort,
        order: opts?.order,
      })
      agents.value = p.items
      total.value = p.total
      page.value = p.page
      pageSize.value = p.page_size
      mergeIntoCache(p.items)
      lastUpdate.value = Date.now()
    } catch (error) {
      console.error('获取 Agent 列表失败:', error)
    } finally {
      loading.value = false
    }
  }

  /** 单条拉取并写入缓存（不触发列表 loading）；失败时返回 undefined */
  const fetchAgentOne = async (agentId: string): Promise<AgentInfo | undefined> => {
    try {
      const a = await agentApi.getAgentOne(agentId)
      cacheById.value = { ...cacheById.value, [agentId]: a }
      return a
    } catch (e) {
      console.error('拉取 Agent 详情失败:', e)
      return undefined
    }
  }

  const getAgentById = (agentId: string): AgentInfo | undefined =>
    cacheById.value[agentId] ?? agents.value.find((a) => a.agent_id === agentId)

  /** PATCH 等返回的单条结果写入缓存与当前列表行 */
  const mergeAgentIntoCache = (a: AgentInfo) => {
    cacheById.value = { ...cacheById.value, [a.agent_id]: a }
    const idx = agents.value.findIndex((x) => x.agent_id === a.agent_id)
    if (idx >= 0) {
      const next = [...agents.value]
      next[idx] = a
      agents.value = next
    }
  }

  return {
    agents,
    total,
    page,
    pageSize,
    loading,
    lastUpdate,
    onlineAgents,
    offlineAgents,
    fetchAgentsPage,
    fetchAgentOne,
    getAgentById,
    mergeAgentIntoCache,
  }
})
