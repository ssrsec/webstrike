/**
 * Axios 封装及接口定义
 * 响应拦截器返回 response.data，故对外类型为 Promise<T>，与 Axios 默认类型不同。
 */
import axios from 'axios'
import { ElMessage } from 'element-plus'
import { HTTP_ORIGIN } from './config'

/** 与拦截器行为一致：方法直接解析为响应体 JSON */
export type ApiClient = {
  get<T = unknown>(url: string, config?: object): Promise<T>
  post<T = unknown>(url: string, data?: unknown, config?: object): Promise<T>
  put<T = unknown>(url: string, data?: unknown, config?: object): Promise<T>
  patch<T = unknown>(url: string, data?: unknown, config?: object): Promise<T>
  delete<T = unknown>(url: string, config?: object): Promise<T>
}

function stringifyErrorDetail(data: unknown): string {
  if (data == null) return ''
  if (typeof data === 'string') return data
  if (Array.isArray(data)) {
    return data
      .map((it) => {
        if (typeof it === 'string') return it
        if (it && typeof it === 'object') {
          const obj = it as { loc?: unknown[]; msg?: string; type?: string }
          const loc = Array.isArray(obj.loc) ? obj.loc.join('.') : ''
          const msg = obj.msg || obj.type || JSON.stringify(it)
          return loc ? `${loc}: ${msg}` : msg
        }
        return String(it)
      })
      .join('；')
  }
  if (typeof data === 'object') {
    const obj = data as { detail?: unknown; message?: unknown; error?: unknown }
    if (obj.detail != null) return stringifyErrorDetail(obj.detail)
    if (obj.message != null) return stringifyErrorDetail(obj.message)
    if (obj.error != null) return stringifyErrorDetail(obj.error)
    try {
      return JSON.stringify(data)
    } catch {
      return String(data)
    }
  }
  return String(data)
}

/** 不依赖 axios 类型导出（部分工具链对 axios 子类型解析不一致） */
function asAxiosError(e: unknown): {
  config?: { url?: string }
  response?: { status: number; data: unknown }
  request?: unknown
  code?: string
  message?: string
} | null {
  if (!e || typeof e !== 'object') return null
  const o = e as Record<string, unknown>
  if (o.isAxiosError === true) return e as never
  if ('response' in o && 'config' in o) return e as never
  return null
}

const raw = axios.create({
  baseURL: `${HTTP_ORIGIN.replace(/\/$/, '')}/api/v1`,
  timeout: 10000,
  headers: {
    'Content-Type': 'application/json',
  },
})

raw.interceptors.request.use(
  (config) => {
    const c = config
    const u = c.url || ''
    if (u.includes('/public/')) return c
    if (u.includes('/auth/login')) return c
    try {
      const t = localStorage.getItem('webstrike_access_token')
      if (t) {
        c.headers = c.headers || {}
        c.headers.Authorization = `Bearer ${t}`
      }
    } catch {
      /* ignore */
    }
    return c
  },
  (error: unknown) => Promise.reject(error),
)

raw.interceptors.response.use(
  // 运行时返回 data；axios 的 CJS 类型为 export=，且 fulfilled 需标成 AxiosResponse
  (response) => response.data as any,
  (error: unknown) => {
    const ax = asAxiosError(error)
    if (!ax) {
      return Promise.reject(error)
    }
    const reqUrl = String(ax.config?.url || '')

    if (ax.response?.status === 401) {
      if (reqUrl.includes('/auth/login')) {
        ElMessage.error('用户名或密码错误')
      } else {
        try {
          localStorage.removeItem('webstrike_access_token')
        } catch {
          /* ignore */
        }
        const lp = localStorage.getItem('webstrike_login_path') || '/login'
        if (window.location.pathname !== lp) {
          ElMessage.warning('登录已过期，请重新登录')
          window.location.href = lp
        }
      }
      return Promise.reject(error)
    }

    if (ax.response) {
      const status = ax.response.status
      const parsed = stringifyErrorDetail(ax.response.data)
      const message = parsed || ax.message

      ElMessage.error(`请求失败 (${status}): ${message}`)
    } else if (ax.request) {
      const isTimeout =
        ax.code === 'ECONNABORTED' ||
        (typeof ax.message === 'string' && ax.message.toLowerCase().includes('timeout'))
      ElMessage.error(
        isTimeout
          ? '请求超时：服务器未及时响应（全局默认 10s）。耗时操作请使用专用接口或稍后重试；请确认网络与 Agent 在线。'
          : '网络错误，请检查服务器连接',
      )
    } else {
      ElMessage.error(`请求配置错误: ${ax.message ?? String(error)}`)
    }
    return Promise.reject(error)
  },
)

const api = raw as unknown as ApiClient
export default api
