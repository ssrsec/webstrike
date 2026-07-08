/**
 * API / WebSocket 根地址。
 * - 生产或未在浏览器：优先 VITE_API_HTTP_ORIGIN，否则默认 http://localhost:8000
 * - 开发 + 浏览器且未设环境变量：自动用「当前页面的 hostname + :8000」，与用局域网 IP 打开 5173 时一致，无需每人改 .env
 */
function resolveHttpOrigin(): string {
  const raw = import.meta.env.VITE_API_HTTP_ORIGIN as string | undefined
  const fromEnv = (raw ?? '').trim()
  if (fromEnv) return fromEnv.replace(/\/$/, '')
  // 生产构建默认同源（Nginx 反代 /api）
  if (import.meta.env.PROD && typeof window !== 'undefined' && window.location?.origin) {
    return window.location.origin.replace(/\/$/, '')
  }
  if (import.meta.env.DEV && typeof window !== 'undefined' && window.location?.hostname) {
    const { protocol, hostname } = window.location
    if (protocol === 'http:' || protocol === 'https:') {
      return `${protocol}//${hostname}:8000`
    }
  }
  return 'http://localhost:8000'
}

export const HTTP_ORIGIN = resolveHttpOrigin()

export function wsApiUrl(path: string): string {
  const o = HTTP_ORIGIN.replace(/\/$/, '')
  const isHttps = o.startsWith('https://')
  const host = o.replace(/^https?:\/\//, '')
  const scheme = isHttps ? 'wss://' : 'ws://'
  const p = path.startsWith('/') ? path : `/${path}`
  return `${scheme}${host}/api/v1${p}`
}
