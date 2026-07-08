/**
 * 类型定义
 */
export type TaskActionType =
  | 'get_cookies'
  | 'get_request_headers'
  | 'get_cached_credentials'
  | 'execute_js'
  | 'fetch_proxy'
  | 'get_history'
  | 'get_bookmarks'
  | 'enable_clipboard_monitor'
  | 'disable_clipboard_monitor'
  | 'set_clipboard_replace'
  | 'get_clipboard_log'
  | 'enumerate_system'
  | 'get_dom_snapshot'
  | 'get_tabs'
  | 'navigate'
  | 'screenshot'
  | 'http_request'
  | 'get_extensions'
  | 'form_capture'
  | 'form_capture_start'
  | 'form_capture_get'
  | 'form_capture_stop'
  | 'self_stop'
  | 'self_uninstall'
  | 'self_update'

export interface AgentInfo {
  id?: string
  agent_id: string
  ip: string
  user_agent: string
  os: string
  last_seen: number
  created_at?: number
  is_online: boolean
  browser?: string
  language?: string
  timezone?: string
  screen_resolution?: string
  platform?: string
  /** 控制台展示用序号 */
  seq?: number | null
  remark?: string | null
  /** 与 Intl 一致的 getTimezoneOffset：UTC−本地，东八区为 -480 */
  timezone_offset_minutes?: number | null
  hb_base_ms?: number | null
  hb_jitter_ms?: number | null
  geo_country?: string | null
  geo_country_name?: string | null
  geo_region?: string | null
  geo_city?: string | null
  /** manifest.json 的 name（用于区分不同扩展包） */
  extension_name?: string | null
  /** 扩展侧探测的出口公网 IP（Geo/国旗以此为准） */
  public_ip?: string | null
  /** 本机内网/多网卡（可能不完整） */
  local_ips?: string[] | null
}

/** GET /admin/agents 分页响应 */
export interface AgentListPage {
  items: AgentInfo[]
  total: number
  page: number
  page_size: number
}

export interface TaskInfo {
  id?: string
  task_id: string
  agent_id: string
  /** 控制台任务多为 plan；旧数据可能为 get_cookies 等字符串 */
  action: string
  payload: Record<string, any>
  status: 'pending' | 'processing' | 'completed' | 'failed'
  created_at: number
}

export interface TaskListPage {
  items: TaskInfo[]
  total: number
  page: number
  page_size: number
}

export interface VaultEntry {
  id?: string
  task_id: string
  agent_id: string
  data_type: string
  data: any
  collected_at: number
}

export interface VaultListPage {
  items: VaultEntry[]
  total: number
  page: number
  page_size: number
}
