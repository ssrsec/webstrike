/**
 * Agent 黑名单（拉黑）：注册拒绝 A001，已连接心跳下发 self_stop
 */
import api from './index'

export interface AgentBlocklistEntry {
  agent_id: string
  created_at?: number
}

export interface AgentBlocklistPage {
  items: AgentBlocklistEntry[]
  total: number
  page: number
  page_size: number
}

export const blocklistApi = {
  list: (params?: { page?: number; page_size?: number; q?: string }): Promise<AgentBlocklistPage> =>
    api.get('/admin/agent-blocklist', { params }),

  add: (agent_id: string): Promise<{ success: boolean; message?: string }> =>
    api.post('/admin/agent-blocklist', { agent_id }),

  remove: (agent_id: string): Promise<{ success: boolean; removed: number }> =>
    api.delete(`/admin/agent-blocklist/${encodeURIComponent(agent_id)}`),
}
