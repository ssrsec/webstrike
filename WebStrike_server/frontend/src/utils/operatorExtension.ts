/**
 * 通过 externally_connectable 调用「操作员扩展」注入 Cookie 并打开标签。
 */

import { copyTextToClipboard } from './copyText'

/** 与 Agent 注册信息对齐，供扩展改写请求头（降低二次验证概率） */
export interface AgentReplayProfile {
  user_agent?: string
  language?: string
  platform?: string
  timezone?: string
  screen_resolution?: string
  browser?: string
  os?: string
  /** 若已由前端算好可直接传，否则扩展按 language 生成 */
  accept_language?: string
}

export interface ReplayProxyPayload {
  host: string
  port: number
  scheme?: string
  auth_user?: string | null
  auth_password?: string | null
  node_id?: string
}

export interface ReplaySessionPayload {
  action: 'replaySession'
  targetUrl: string
  cookies: Record<string, unknown>[]
  requestHeaders?: Record<string, string>
  /** 不填或 null 表示不使用扩展自动改代理（你可自行配置系统/浏览器代理） */
  proxy?: ReplayProxyPayload | null
  /** 与 Agent 一致的 UA / 语言等，扩展用 DNR 仅作用于本次新开的标签 */
  agentProfile?: AgentReplayProfile | null
  /** 可选：补齐 local/session storage（应对 SPA token 不在 Cookie 的场景） */
  storageSnapshot?: {
    localStorage?: Record<string, string>
    sessionStorage?: Record<string, string>
  } | null
  restoreProxyAfterMs?: number
}

const STORAGE_KEY = 'webstrike_operator_extension_id'

/** 页面「保存到浏览器」的扩展 ID（优先于 .env） */
export function getStoredOperatorExtensionId(): string {
  if (typeof localStorage === 'undefined') return ''
  return (localStorage.getItem(STORAGE_KEY) || '').trim()
}

export function setStoredOperatorExtensionId(id: string): void {
  const t = id.trim()
  if (t) localStorage.setItem(STORAGE_KEY, t)
  else localStorage.removeItem(STORAGE_KEY)
}

function getExtensionId(): string {
  const stored = getStoredOperatorExtensionId()
  if (stored) return stored
  const id = (import.meta.env.VITE_OPERATOR_EXTENSION_ID as string) || ''
  return typeof id === 'string' ? id.trim() : ''
}

export function hasOperatorExtensionConfigured(): boolean {
  return !!getExtensionId()
}

interface ChromeRuntimeBridge {
  runtime?: {
    sendMessage: (
      extensionId: string,
      message: unknown,
      responseCallback?: (response: Record<string, unknown>) => void,
    ) => void
    lastError?: { message?: string }
  }
}

export function sendReplayToOperatorExtension(
  payload: Omit<ReplaySessionPayload, 'action'>,
): Promise<Record<string, unknown>> {
  const extId = getExtensionId()
  if (!extId) {
    return Promise.reject(new Error('请在本页填写扩展 ID 并保存（仅首次）'))
  }
  const chromeObj =
    typeof window !== 'undefined'
      ? (window as Window & { chrome?: ChromeRuntimeBridge }).chrome
      : undefined
  const rt = chromeObj?.runtime
  if (!rt?.sendMessage) {
    return Promise.reject(
      new Error('当前页面未暴露 chrome.runtime.sendMessage（请使用 Chrome，并重载操作员扩展后重试）'),
    )
  }
  const full: ReplaySessionPayload = {
    action: 'replaySession',
    targetUrl: payload.targetUrl,
    cookies: payload.cookies,
    requestHeaders: payload.requestHeaders,
    proxy: payload.proxy ?? null,
    agentProfile: payload.agentProfile ?? null,
    storageSnapshot: payload.storageSnapshot ?? null,
    restoreProxyAfterMs: payload.restoreProxyAfterMs,
  }
  return new Promise((resolve, reject) => {
    try {
      rt.sendMessage(extId, full, (response: Record<string, unknown>) => {
        const err = rt.lastError
        if (err?.message) {
          reject(new Error(err.message))
          return
        }
        if (response && response.success === false) {
          reject(new Error(String(response.error || '扩展返回失败')))
          return
        }
        resolve(response || {})
      })
    } catch (e: unknown) {
      reject(e instanceof Error ? e : new Error(String(e)))
    }
  })
}

export async function copyReplayPayloadJson(payload: unknown): Promise<void> {
  const ok = await copyTextToClipboard(JSON.stringify(payload, null, 2))
  if (!ok) throw new Error('复制失败，请手动复制')
}
