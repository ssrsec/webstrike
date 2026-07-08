/**
 * Agent 相关 API
 */
import axios from 'axios'
import api from './index'
import { HTTP_ORIGIN } from './config'
import type {
  AgentInfo,
  AgentListPage,
  TaskInfo,
  TaskListPage,
  VaultEntry,
  VaultListPage,
  TaskActionType,
} from '../types'

export const agentApi = {
  /** 分页列表（大规模部署请配合 lookup / item） */
  getAgentsPage: (params: {
    page?: number
    page_size?: number
    online_only?: boolean
    offline_only?: boolean
    blocklist_only?: boolean
    q?: string
    sort?: string
    order?: string
  }): Promise<AgentListPage> => {
    return api.get('/admin/agents', { params })
  },

  /** 下拉远程搜索：q 为空则返回最近活跃的一批 */
  lookupAgents: (q?: string, limit?: number): Promise<AgentInfo[]> => {
    return api.get('/admin/agents/lookup', {
      params: { q: q ?? '', limit: limit ?? 80 },
    })
  },

  /** 单条 Agent（详情页、补全下拉） */
  getAgentOne: (agentId: string): Promise<AgentInfo> => {
    return api.get(`/admin/agents/item/${encodeURIComponent(agentId)}`)
  },

  patchAgentRemark: (agentId: string, remark: string): Promise<AgentInfo> => {
    return api.patch(`/admin/agents/item/${encodeURIComponent(agentId)}/remark`, { remark })
  },

  /** Beacon：间隔(ms) + 抖动百分比 0～99（Cobalt Strike 风格，由心跳 beacon 下发） */
  patchAgentBeacon: (
    agentId: string,
    body: { hb_base_ms: number; hb_jitter_pct: number },
  ): Promise<AgentInfo> => {
    return api.patch(`/admin/agents/item/${encodeURIComponent(agentId)}/beacon`, body)
  },

  /** 后端机器上的 IPv4 候选（多网卡），与浏览器 WebRTC 探测合并 */
  getHostIpv4Candidates: (): Promise<{ items: string[] }> =>
    api.get('/admin/host-ipv4-candidates'),

  /** 读取已保存的 C2 主机地址候选列表（从数据库） */
  getC2HostCandidates: (): Promise<{ items: string[] }> =>
    api.get('/admin/c2-host-candidates'),

  /** 保存 C2 主机地址候选列表到数据库 */
  saveC2HostCandidates: (items: string[]): Promise<{ success: boolean; saved_count: number }> =>
    api.post('/admin/c2-host-candidates', { items }),

  /** HTTP 传输加密：是否启用 + 与后端一致的 Base64 密钥（由服务端配置/初始化） */
  getAgentTransportEmbed: (): Promise<{ transport_enc: boolean; key_b64: string | null }> =>
    api.get('/admin/agent-transport-embed'),

  /** 是否已配置服务端 CRX 签名私钥（默认随镜像提供 extension.pem；未检测到则仅 ZIP） */
  getAgentCrxPackStatus: (): Promise<{ enabled: boolean }> =>
    api.get('/admin/agent-extension/crx-pack-status'),

  /**
   * 将生成的扩展 ZIP 发到后端签名为 CRX3（需登录 JWT；不走默认 axios 拦截器以便正确处理 blob 错误体）
   */
  packAgentExtensionCrx: async (
    zipBlob: Blob,
    basename: string,
  ): Promise<{ blob: Blob; filename: string }> => {
    const origin = HTTP_ORIGIN.replace(/\/$/, '')
    const token = (() => {
      try {
        return localStorage.getItem('webstrike_access_token') || ''
      } catch {
        return ''
      }
    })()
    const form = new FormData()
    form.append('basename', basename)
    form.append('file', zipBlob, `${basename || 'extension'}.zip`)
    const res = await axios.post(`${origin}/api/v1/admin/agent-extension/pack-crx`, form, {
      headers: token ? { Authorization: `Bearer ${token}` } : {},
      responseType: 'blob',
      timeout: 120000,
      validateStatus: () => true,
    })
    const cd = res.headers['content-disposition'] || res.headers['Content-Disposition']
    let fname = `${basename || 'extension'}.crx`
    if (typeof cd === 'string') {
      const star = /filename\*\s*=\s*UTF-8''([^;\n]+)/i.exec(cd)
      const plain = /filename\s*=\s*("?)([^";\n]+)\1/i.exec(cd)
      try {
        if (star?.[1]) fname = decodeURIComponent(star[1])
        else if (plain?.[2]) fname = plain[2].trim()
      } catch {
        /* keep default */
      }
    }
    if (res.status !== 200) {
      let msg = `HTTP ${res.status}`
      try {
        const text = await (res.data as Blob).text()
        const j = JSON.parse(text) as { detail?: unknown }
        if (j.detail != null) {
          msg = typeof j.detail === 'string' ? j.detail : JSON.stringify(j.detail)
        }
      } catch {
        /* ignore */
      }
      throw new Error(msg)
    }
    return { blob: res.data as Blob, filename: fname }
  },

  // 创建任务
  createTask: (data: {
    agent_id: string
    action: TaskActionType
    payload: Record<string, any>
  }): Promise<{ task_id: string; success: boolean; message: string }> => {
    return api.post('/admin/tasks', data)
  },

  // 获取 Agent 的任务历史（服务端分页/搜索）
  getAgentTasksPage: (
    agentId: string,
    params?: {
      page?: number
      page_size?: number
      status?: 'pending' | 'processing' | 'completed' | 'failed'
      q?: string
    },
  ): Promise<TaskListPage> => {
    return api.get(`/admin/tasks/${agentId}`, { params })
  },

  // 兼容旧调用：默认拉第一页较大容量
  getAgentTasks: async (agentId: string): Promise<TaskInfo[]> => {
    const r = await agentApi.getAgentTasksPage(agentId, { page: 1, page_size: 200 })
    return r.items
  },

  // 获取 Agent 的 Vault 数据（服务端分页/搜索）
  getAgentVaultPage: (
    agentId: string,
    params?: {
      page?: number
      page_size?: number
      q?: string
    },
  ): Promise<VaultListPage> => {
    return api.get(`/admin/vault/${agentId}`, { params })
  },

  // 兼容旧调用：默认拉第一页较大容量
  getAgentVault: async (agentId: string): Promise<VaultEntry[]> => {
    const r = await agentApi.getAgentVaultPage(agentId, { page: 1, page_size: 200 })
    return r.items
  },

  // 拉黑终端：写入黑名单 + 删 Agent 记录与任务/Vault
  deleteAgent: (agentId: string): Promise<{ success: boolean; message: string }> => {
    return api.delete(`/admin/agents/${agentId}`)
  },

  // 清除 Agent 数据
  clearAgentData: (agentId: string): Promise<{ success: boolean; message: string; deleted_tasks: number; deleted_vaults: number }> => {
    return api.delete(`/admin/agents/${agentId}/data`)
  },

  // 清空离线 Agent
  clearOfflineAgents: (): Promise<{ success: boolean; message: string; deleted_agents: number; deleted_tasks: number; deleted_vaults: number }> => {
    return api.delete('/admin/agents/offline')
  },

  /** 获取会话复用包（Cookie + 可选代理），供操作员扩展注入 */
  getReplayContext: (
    agentId: string,
    body: {
      target_url: string
      proxy_node_id?: string | null
      proxy_connect_host?: string | null
    },
  ): Promise<{
    ok: boolean
    target_url: string
    cookies: Record<string, unknown>[]
    cookies_source: string
    cookies_total_before_filter: number
    request_headers: Record<string, string>
    request_headers_source: string
    proxy: Record<string, unknown> | null
    agent_profile?: Record<string, string>
    storage_snapshot?: {
      localStorage?: Record<string, string>
      sessionStorage?: Record<string, string>
    }
    storage_source?: string
    warnings: string[]
  }> => {
    // 后端会向在线 Agent 经 WS 拉 Cookie，wait 可达 ~28s；全局 axios 仅 10s 会误报「网络错误」
    return api.post(
      `/admin/agents/${encodeURIComponent(agentId)}/replay-context`,
      body,
      { timeout: 45000 },
    )
  },

  /**
   * 创建操作员本机 MITM 代理会话（HTTPS 在操作员电脑终结，请求经 WS → Agent 扩展 fetch）
   */
  createOperatorMitmSession: (
    body: { agent_id: string; in_tab_context?: boolean; ttl_sec?: number },
  ): Promise<{
    ok: boolean
    session_id: string
    agent_id: string
    websocket_path: string
    websocket_url_hint: string
    in_tab_context: boolean
    note: string
  }> => api.post('/admin/operator-mitm/session', body, { timeout: 15000 }),

  /** 入队 get_tabs，立即返回 task_id（不阻塞等待 Agent） */
  startBrowserTabsTask: (agentId: string): Promise<{ task_id: string }> =>
    api.post(`/admin/agents/item/${encodeURIComponent(agentId)}/browser-tabs/start`),

  /** 单次查询任务是否已有结果；控制台应短间隔轮询直至 pending=false 或超时 */
  pollBrowserTabsTask: (
    agentId: string,
    taskId: string,
  ): Promise<{
    pending: boolean
    ok: boolean
    tabs?: { id: number; title?: string; url?: string; active?: boolean }[]
    error?: string | null
  }> =>
    api.get(`/admin/agents/item/${encodeURIComponent(agentId)}/browser-tabs/poll`, {
      params: { task_id: taskId },
    }),
}
