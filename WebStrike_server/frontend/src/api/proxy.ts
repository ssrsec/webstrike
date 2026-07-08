/**
 * 代理节点 + 统计
 */
import api from './index'
import { HTTP_ORIGIN } from './config'

export interface ProxyNodeInfo {
  node_id: string
  port: number
  agent_id: string
  listen_host: string
  enabled: boolean
  auth_user?: string
  created_at: number
  stats: Record<string, number | string | undefined>
  agent_ws_online: boolean
}

export interface ProxyNodeListPage {
  items: ProxyNodeInfo[]
  total: number
  page: number
  page_size: number
}

export interface StatsSummary {
  agents_total: number
  agents_online: number
  tasks_total: number
  tasks_by_status: Record<string, number>
  vault_entries: number
  proxy_nodes: number
}

export interface OperatorProxyConnection {
  host: string
  port: number
  scheme: string
  auth_user?: string | null
  auth_password?: string | null
  node_id: string
}

export const proxyApi = {
  listNodesPage: (params?: { page?: number; page_size?: number; q?: string }): Promise<ProxyNodeListPage> =>
    api.get('/admin/proxy/nodes', { params }),

  /** 无节点则自动在 31000–31999 选端口创建并绑定该 Agent */
  ensureNodeForAgent: (
    agentId: string,
    listenHost = '0.0.0.0',
  ): Promise<ProxyNodeInfo> =>
    api.post('/admin/proxy/nodes/ensure', {
      agent_id: agentId,
      listen_host: listenHost,
    }),

  /** 操作员浏览器连接代理用（主机、端口、认证） */
  getOperatorConnection: (
    nodeId: string,
    connectHostOverride?: string,
  ): Promise<OperatorProxyConnection> =>
    api.get(
      `/admin/proxy/nodes/${encodeURIComponent(nodeId)}/operator-connection`,
      {
        params: connectHostOverride
          ? { connect_host: connectHostOverride }
          : {},
      },
    ),

  createNode: (data: {
    port: number
    agent_id: string
    listen_host?: string
    enabled?: boolean
    auth_user?: string
    auth_password?: string
  }): Promise<ProxyNodeInfo> => api.post('/admin/proxy/nodes', data),
  updateNode: (
    nodeId: string,
    data: Partial<{
      enabled: boolean
      agent_id: string
      listen_host: string
      auth_user: string
      auth_password: string
    }>,
  ): Promise<ProxyNodeInfo> => api.patch(`/admin/proxy/nodes/${nodeId}`, data),
  deleteNode: (nodeId: string): Promise<{ success: boolean }> =>
    api.delete(`/admin/proxy/nodes/${nodeId}`),
  reload: (): Promise<{ success: boolean }> => api.post('/admin/proxy/nodes/reload'),
  statsSummary: (): Promise<StatsSummary> => api.get('/admin/stats/summary'),
}

export function vaultExportUrl(agentId: string): string {
  const base = `${HTTP_ORIGIN.replace(/\/$/, '')}/api/v1`
  return `${base}/admin/vault/${encodeURIComponent(agentId)}/export`
}
