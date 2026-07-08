/**
 * 控制台审计日志
 */
import api from './index'

export interface AuditLogRow {
  _id: string
  created_at: number
  category: string
  action: string
  username?: string | null
  client_ip: string
  user_agent: string
  summary: string
  detail: Record<string, unknown>
}

export interface AuditLogListResult {
  items: AuditLogRow[]
  total: number
  page: number
  page_size: number
}

export const auditLogsApi = {
  list: (params: { page?: number; page_size?: number; q?: string }): Promise<AuditLogListResult> =>
    api.get('/admin/audit-logs', { params }),

  clear: (): Promise<{ ok: boolean; deleted_count: number }> => api.post('/admin/audit-logs/clear'),
}
