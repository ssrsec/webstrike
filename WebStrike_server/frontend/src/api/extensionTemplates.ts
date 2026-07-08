/**
 * 扩展模板（上传成品 ZIP，生成 Agent 时仅允许基于模板注入）
 */
import api from './index'

export interface ExtensionTemplateMeta {
  template_id: string
  name: string
  description: string
  icon_base64?: string | null
  /** image/png、image/jpeg、image/webp、image/svg+xml 等；旧模板可能为空 */
  icon_mime?: string | null
  service_worker_path?: string | null
  created_at?: number
  updated_at?: number
}

export interface ExtensionTemplateDetail extends ExtensionTemplateMeta {
  manifest?: Record<string, unknown>
}

export interface ExtensionTemplateListResult {
  items: ExtensionTemplateMeta[]
  page: number
  page_size: number
  total: number
  q: string
}

export const extensionTemplatesApi = {
  list: (params?: { q?: string; page?: number; page_size?: number }): Promise<ExtensionTemplateListResult> =>
    api.get('/admin/extension-templates', {
      params: {
        q: params?.q ?? '',
        page: params?.page ?? 1,
        page_size: params?.page_size ?? 10,
      },
    }),

  get: (templateId: string): Promise<ExtensionTemplateDetail> =>
    api.get(`/admin/extension-templates/${encodeURIComponent(templateId)}`),

  create: (file: File, name?: string, description?: string): Promise<{ success: boolean; template_id: string }> => {
    const fd = new FormData()
    fd.append('file', file, file.name)
    if (name != null && name !== '') fd.append('name', name)
    if (description != null && description !== '') fd.append('description', description)
    return api.post('/admin/extension-templates', fd, {
      headers: { 'Content-Type': 'multipart/form-data' },
      timeout: 120000,
    })
  },

  update: (
    templateId: string,
    body: { name?: string; description?: string; iconFile?: File | null },
  ): Promise<{ success: boolean }> => {
    const fd = new FormData()
    if (body.name != null) fd.append('name', body.name)
    if (body.description != null) fd.append('description', body.description)
    if (body.iconFile) fd.append('icon_file', body.iconFile)
    return api.patch(`/admin/extension-templates/${encodeURIComponent(templateId)}`, fd, {
      headers: { 'Content-Type': 'multipart/form-data' },
      timeout: 60000,
    })
  },

  remove: (templateId: string): Promise<{ success: boolean }> =>
    api.delete(`/admin/extension-templates/${encodeURIComponent(templateId)}`),

  /** 下载模板原始 ZIP（二进制，用于生成器注入） */
  downloadZipBuffer: async (templateId: string): Promise<ArrayBuffer> => {
    const axios = (await import('axios')).default
    const { HTTP_ORIGIN } = await import('./config')
    const token = localStorage.getItem('webstrike_access_token')
    const res = await axios.get(
      `${HTTP_ORIGIN.replace(/\/$/, '')}/api/v1/admin/extension-templates/${encodeURIComponent(templateId)}/zip`,
      {
        responseType: 'arraybuffer',
        timeout: 120000,
        headers: token ? { Authorization: `Bearer ${token}` } : {},
      },
    )
    return res.data as ArrayBuffer
  },
}
