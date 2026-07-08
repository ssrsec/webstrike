import { HTTP_ORIGIN } from '../api/config'

let cache: Record<string, string> | null = null
let loading: Promise<void> | null = null

/** 拉取服务端短码表（与 Agent 回传字段 c 对应） */
export async function ensureLexicon(): Promise<void> {
  if (cache) return
  if (loading) return loading
  loading = (async () => {
    try {
      const r = await fetch(`${HTTP_ORIGIN}/api/v1/public/lexicon`)
      if (r.ok) {
        cache = (await r.json()) as Record<string, string>
      }
    } catch {
      cache = {}
    } finally {
      loading = null
    }
  })()
  return loading
}

export function resolveAgentCode(code: string | undefined | null): string {
  if (!code || typeof code !== 'string') return ''
  const k = code.trim()
  if (!k) return ''
  return cache?.[k] || k
}
