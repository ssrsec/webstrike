import api from './index'

export interface SiteSettings {
  login_path_hidden: boolean
  anonymous_root_redirect_url: string | null
  login_path: string
  /** 内置 `nginx` 或自定义模板 Mongo ObjectId 字符串 */
  decoy_template: string
}

export interface DecoyTemplateSummary {
  id: string
  name: string
  updated_at?: number
  updated_by?: string
}

export interface DecoyTemplateListResponse {
  ok: boolean
  items: DecoyTemplateSummary[]
  total: number
  page: number
  page_size: number
  /** 当前站点选中的自定义模板 id；内置 nginx 时为空字符串 */
  active_decoy_template_id?: string
}

export const consoleApi = {
  getSiteSettings: (): Promise<SiteSettings> => api.get('/admin/console/site-settings'),

  patchSiteSettings: (body: Partial<SiteSettings>): Promise<SiteSettings> =>
    api.patch('/admin/console/site-settings', body),

  listDecoyTemplates: (params?: {
    page?: number
    page_size?: number
    /** 为 true 时不分页，最多 500 条，仅 id/name，供下拉框 */
    for_select?: boolean
  }): Promise<DecoyTemplateListResponse> =>
    api.get('/admin/console/decoy-templates', { params }),

  getDecoyTemplate: (id: string): Promise<{ ok: boolean; id: string; name: string; html: string }> =>
    api.get(`/admin/console/decoy-templates/${encodeURIComponent(id)}`),

  createDecoyTemplate: (body: { name: string; html: string }): Promise<{ ok: boolean; id: string }> =>
    api.post('/admin/console/decoy-templates', body),

  patchDecoyTemplate: (
    id: string,
    body: { name?: string; html?: string },
  ): Promise<{ ok: boolean; id: string; name: string; html: string }> =>
    api.patch(`/admin/console/decoy-templates/${encodeURIComponent(id)}`, body),

  deleteDecoyTemplate: (id: string): Promise<{ ok: boolean; deleted: string }> =>
    api.delete(`/admin/console/decoy-templates/${encodeURIComponent(id)}`),

  getNoiseConfig: (): Promise<{ rules: Record<string, unknown> }> =>
    api.get('/admin/console/noise-config'),

  putNoiseConfig: (rules: Record<string, unknown>): Promise<{ rules: Record<string, unknown> }> =>
    api.put('/admin/console/noise-config', { rules }),

  getRoutingConfig: (): Promise<{ rules: Record<string, unknown> }> =>
    api.get('/admin/console/routing-config'),

  putRoutingConfig: (rules: Record<string, unknown>): Promise<{ rules: Record<string, unknown> }> =>
    api.put('/admin/console/routing-config', { rules }),
}
