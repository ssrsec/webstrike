/**
 * 将 Agent 回传 JSON 转为可读的「分区视图模型」，供任务结果弹窗按类型渲染。
 * 与 agent/background.js 中各 Action 的返回结构对齐。
 */

export type VaultImageMeta = { url?: string; tab_id?: number; timestamp?: number }

export type ExecuteJsView = {
  success: boolean
  error?: string
  tab_id?: number
  tab_url?: string
  tab_title?: string
  resultKind: string
  resultChars: number
  preview: string
  fullJson: string
}

export type HttpView = {
  ok: boolean
  error?: string
  status?: number
  statusText?: string
  headerRows: { key: string; value: string }[]
  bodyLen: number
  bodyPreview: string
}

export type RequestHeadersView = {
  headerRows: { key: string; value: string; level: 'critical' | 'important' | 'normal' }[]
  count: number
  bufferTotal?: number
  targetUrl?: string
  targetHost?: string
  latestUrl?: string
  latestMethod?: string
  latestTabId?: number
  code?: string
  detail?: string
  source?: string
  itemRows: {
    url: string
    method?: string
    tab_id?: number
    timestamp?: number
    header_count: number
  }[]
}

export type VaultSection =
  | { id: string; title: string; kind: 'error_block'; payload: unknown }
  | { id: string; title: string; kind: 'cookies'; rows: any[]; count: number; note?: string; code?: string }
  | { id: string; title: string; kind: 'execute_js'; exec: ExecuteJsView }
  | { id: string; title: string; kind: 'fetch_proxy'; record: Record<string, unknown> }
  | { id: string; title: string; kind: 'history'; days?: number; count: number; rows: any[] }
  | { id: string; title: string; kind: 'bookmarks'; count: number; tree: any[] }
  | { id: string; title: string; kind: 'clipboard_toggle'; record: Record<string, unknown> }
  | { id: string; title: string; kind: 'clipboard_log'; rows: any[]; monitor?: boolean; cleared?: boolean; count?: number }
  | { id: string; title: string; kind: 'enumerate'; extensions: any[]; pageContext?: unknown }
  | { id: string; title: string; kind: 'dom_snapshot'; url?: string; pageTitle?: string; timestamp?: number; htmlLen: number; htmlPreview: string; htmlFull: string }
  | { id: string; title: string; kind: 'tabs'; rows: any[] }
  | { id: string; title: string; kind: 'navigate'; record: Record<string, unknown> }
  | { id: string; title: string; kind: 'simple_ok'; record: Record<string, unknown>; subtitle?: string }
  | { id: string; title: string; kind: 'screenshot_meta'; url?: string; tab_id?: number; timestamp?: number; note?: string }
  | { id: string; title: string; kind: 'http'; http: HttpView }
  | { id: string; title: string; kind: 'request_headers'; headersView: RequestHeadersView }
  | { id: string; title: string; kind: 'downloads'; rows: any[]; count: number; total?: number; error?: string }
  | { id: string; title: string; kind: 'storage'; record: Record<string, unknown> }
  | { id: string; title: string; kind: 'keylogger'; record: Record<string, unknown> }
  | { id: string; title: string; kind: 'inject_script'; record: Record<string, unknown> }
  | { id: string; title: string; kind: 'network_logs'; rows: any[]; count: number; error?: string }
  | { id: string; title: string; kind: 'extensions_list'; rows: any[]; count: number; total?: number; enabledOnly?: boolean }
  | { id: string; title: string; kind: 'form_capture'; entries: any[]; count: number; cleared?: boolean }
  | { id: string; title: string; kind: 'self_action'; record: Record<string, unknown> }
  | { id: string; title: string; kind: 'primitive'; value: unknown }
  | { id: string; title: string; kind: 'json_fallback'; data: unknown }

export type VaultViewModel = {
  imageUrl: string
  imageMeta: VaultImageMeta | null
  sections: VaultSection[]
  rawJson: string
}

const OPCODE_CN: Record<number, string> = {
  1: '获取 Cookies',
  2: '执行 JavaScript',
  3: '获取代理信息',
  4: '浏览历史',
  5: '书签导出',
  6: '启用剪贴板监控',
  7: '禁用剪贴板监控',
  8: '设置剪贴板替换规则',
  9: '拉取剪贴板日志',
  10: '系统信息枚举',
  11: 'DOM 快照',
  12: '列出所有标签页',
  13: '页面导航',
  14: '可见区域截图',
  15: 'HTTP 请求 (Tab 上下文)',
  22: '获取请求头',
  23: '表单采集',
  21: '获取浏览器拓展信息',
  90: '远程停用',
  91: '远程卸除扩展',
  92: '远程更新扩展',
}

export function vaultSectionTitleByOpcode(op: number, idx: number, ok?: unknown): string {
  const base = OPCODE_CN[op] || `步骤 ${idx + 1}（opcode ${op}）`
  if (ok === true) return `${base} · 成功`
  if (ok === false) return `${base} · 失败`
  return base
}

function safeStringify(data: unknown, space = 2): string {
  try {
    return JSON.stringify(data, null, space)
  } catch {
    return String(data)
  }
}

function tryExtractScreenshot(obj: unknown): { url: string; meta: VaultImageMeta } | null {
  if (!obj || typeof obj !== 'object') return null
  const o = obj as Record<string, unknown>
  const shot =
    typeof o.dataUrl === 'string'
      ? o.dataUrl
      : typeof o.screenshot === 'string'
        ? o.screenshot
        : ''
  if (!shot.startsWith('data:image')) return null
  return {
    url: shot,
    meta: {
      url: (o.url || o.page_url) as string | undefined,
      tab_id: (o.tab_id ?? o.tabId) as number | undefined,
      timestamp: o.timestamp as number | undefined,
    },
  }
}

function deepFindScreenshot(root: unknown): { url: string; meta: VaultImageMeta } | null {
  const stack: unknown[] = [root]
  const seen = new Set<unknown>()
  while (stack.length) {
    const cur = stack.pop()
    if (!cur || typeof cur !== 'object') continue
    if (seen.has(cur)) continue
    seen.add(cur)
    const hit = tryExtractScreenshot(cur)
    if (hit) return hit
    if (Array.isArray(cur)) {
      for (const it of cur) stack.push(it)
    } else {
      for (const v of Object.values(cur as Record<string, unknown>)) stack.push(v)
    }
  }
  return null
}

function looksLikeTabRow(x: unknown): boolean {
  if (!x || typeof x !== 'object') return false
  const o = x as Record<string, unknown>
  return typeof o.id === 'number' && (typeof o.url === 'string' || typeof o.title === 'string')
}

function summarizeExecuteJs(d: Record<string, unknown>): ExecuteJsView {
  const success = d.success !== false && !d.error
  let resultKind: string = typeof d.result
  if (d.result === null) resultKind = 'null'
  if (Array.isArray(d.result)) resultKind = 'array'
  if (d.result && typeof d.result === 'object' && (d.result as { error?: unknown }).error) {
    resultKind = 'runtime_error'
  }
  let fullJson = ''
  try {
    fullJson = JSON.stringify(d.result, null, 2)
  } catch {
    fullJson = String(d.result)
  }
  const maxPreview = 4000
  const preview = fullJson.length > maxPreview ? `${fullJson.slice(0, maxPreview)}\n\n…（共 ${fullJson.length} 字符，完整内容见下方折叠）` : fullJson
  return {
    success: !!success && !(d.result && typeof d.result === 'object' && (d.result as { error?: unknown }).error),
    error: typeof d.error === 'string' ? d.error : undefined,
    tab_id: typeof d.tab_id === 'number' ? d.tab_id : undefined,
    tab_url: typeof d.tab_url === 'string' ? d.tab_url : undefined,
    tab_title: typeof d.tab_title === 'string' ? d.tab_title : undefined,
    resultKind,
    resultChars: fullJson.length,
    preview,
    fullJson: fullJson || '—',
  }
}

function buildHttpView(d: Record<string, unknown>): HttpView {
  const ok = d.success !== false && !d.error
  const headers = d.headers && typeof d.headers === 'object' ? (d.headers as Record<string, string>) : {}
  const headerRows = Object.entries(headers).map(([key, value]) => ({
    key,
    value: typeof value === 'string' ? value : safeStringify(value, 0),
  }))
  const body = typeof d.body === 'string' ? d.body : d.body != null ? String(d.body) : ''
  const maxB = 12000
  return {
    ok: !!ok,
    error: typeof d.error === 'string' ? d.error : undefined,
    status: typeof d.status === 'number' ? d.status : undefined,
    statusText: typeof d.statusText === 'string' ? d.statusText : undefined,
    headerRows,
    bodyLen: body.length,
    bodyPreview: body.length > maxB ? `${body.slice(0, maxB)}\n\n…（正文共 ${body.length} 字符）` : body || '—',
  }
}

function buildRequestHeadersView(d: Record<string, unknown>): RequestHeadersView {
  const CRITICAL_HEADERS = new Set([
    'authorization',
    'proxy-authorization',
    'cookie',
    'x-api-key',
    'x-auth-token',
    'x-access-token',
    'x-csrf-token',
    'x-xsrf-token',
    'set-cookie',
  ])
  const IMPORTANT_HEADERS = new Set([
    'user-agent',
    'sec-ch-ua',
    'sec-ch-ua-mobile',
    'sec-ch-ua-platform',
    'origin',
    'referer',
    'x-requested-with',
  ])

  const hmap = d.request_headers && typeof d.request_headers === 'object' ? (d.request_headers as Record<string, unknown>) : {}
  const headerRows = Object.entries(hmap)
    .map(([key, value]) => ({
      key,
      value: typeof value === 'string' ? value : safeStringify(value, 0),
      level: (() => {
        const k = key.toLowerCase()
        if (CRITICAL_HEADERS.has(k)) return 'critical' as const
        if (IMPORTANT_HEADERS.has(k)) return 'important' as const
        return 'normal' as const
      })(),
    }))
    .sort((a, b) => {
      const rank = (x: 'critical' | 'important' | 'normal') => (x === 'critical' ? 0 : x === 'important' ? 1 : 2)
      const ra = rank(a.level)
      const rb = rank(b.level)
      if (ra !== rb) return ra - rb
      return a.key.localeCompare(b.key)
    })

  const items = Array.isArray(d.items) ? d.items : []
  const itemRows = items.slice(0, 20).map((it) => {
    const row = it && typeof it === 'object' ? (it as Record<string, unknown>) : {}
    const rowHeaders = row.headers && typeof row.headers === 'object' ? (row.headers as Record<string, unknown>) : {}
    return {
      url: typeof row.url === 'string' ? row.url : '—',
      method: typeof row.method === 'string' ? row.method : undefined,
      tab_id: typeof row.tab_id === 'number' ? row.tab_id : undefined,
      timestamp:
        typeof row.timestamp === 'number'
          ? row.timestamp
          : typeof row.time === 'number'
            ? row.time
            : undefined,
      header_count: Object.keys(rowHeaders).length,
    }
  })

  const latest = d.latest && typeof d.latest === 'object' ? (d.latest as Record<string, unknown>) : {}
  return {
    headerRows,
    count: typeof d.count === 'number' ? d.count : itemRows.length,
    bufferTotal: typeof d.buffer_total === 'number' ? d.buffer_total : undefined,
    targetUrl: typeof d.target_url === 'string' ? d.target_url : undefined,
    targetHost: typeof d.target_host === 'string' ? d.target_host : undefined,
    latestUrl: typeof latest.url === 'string' ? latest.url : undefined,
    latestMethod: typeof latest.method === 'string' ? latest.method : undefined,
    latestTabId: typeof latest.tab_id === 'number' ? latest.tab_id : undefined,
    code: typeof d.c === 'string' ? d.c : undefined,
    detail: typeof d.detail === 'string' ? d.detail : undefined,
    source: typeof d.request_headers_source === 'string' ? d.request_headers_source : undefined,
    itemRows,
  }
}

function bookmarksToTree(nodes: any[]): any[] {
  return (nodes || []).map((n) => {
    if (n.url) {
      return { label: n.title || n.url || '书签', url: n.url, isBookmark: true }
    }
    return {
      label: n.title || '文件夹',
      children: bookmarksToTree(n.children || []),
      isBookmark: false,
    }
  })
}

function historyRows(items: any[]) {
  return (items || []).map((h) => ({
    ...h,
    lastVisitTimeFmt:
      typeof h.lastVisitTime === 'number'
        ? new Date(h.lastVisitTime).toLocaleString('zh-CN')
        : '—',
  }))
}

function buildCookiesSection(id: string, title: string, d: Record<string, any>): VaultSection {
  const rows = Array.isArray(d.cookies) ? d.cookies : []
  return {
    id,
    title,
    kind: 'cookies',
    rows,
    count: typeof d.count === 'number' ? d.count : rows.length,
    note: typeof d.note === 'string' ? d.note : undefined,
    code: typeof d.c === 'string' ? d.c : undefined,
  }
}

/** 回传根层偶见 { data: { chain } }，与链上步骤偶见 { data: { extensions_detected } } 包一层 */
function unwrapVaultRoot(data: unknown): unknown {
  if (!data || typeof data !== 'object' || Array.isArray(data)) return data
  const d = data as Record<string, unknown>
  const inner = d.data
  if (inner && typeof inner === 'object' && !Array.isArray(inner)) {
    const ic = inner as Record<string, unknown>
    if (Array.isArray(ic.chain)) return inner
    if ('extensions_detected' in ic || 'page_context' in ic) return inner
  }
  return data
}

function normalizeEnumerateRecord(d: Record<string, any>): { extensions: any[]; pageContext: unknown } {
  let x: Record<string, any> = d
  if (d.data && typeof d.data === 'object' && !Array.isArray(d.data)) {
    const inner = d.data as Record<string, any>
    if (
      'extensions_detected' in inner ||
      'page_context' in inner ||
      'extensionsDetected' in inner ||
      'pageContext' in inner
    ) {
      x = { ...d, ...inner }
    }
  }
  const ex =
    x.extensions_detected ??
    x.extensionsDetected ??
    (Array.isArray(x.extensions) ? x.extensions : undefined)
  const extensions = Array.isArray(ex) ? ex : []
  const pageContext = x.page_context ?? x.pageContext
  return { extensions, pageContext }
}

function normalizeChainStepPayload(payload: unknown): unknown {
  if (!payload || typeof payload !== 'object' || Array.isArray(payload)) return payload
  const p = payload as Record<string, unknown>
  const inner = p.data
  if (!inner || typeof inner !== 'object' || Array.isArray(inner)) return payload
  const dr = inner as Record<string, unknown>
  if (
    'extensions_detected' in dr ||
    'page_context' in dr ||
    'extensionsDetected' in dr ||
    'pageContext' in dr
  ) {
    return { ...p, ...dr }
  }
  return payload
}

function sectionsFromOpcode(code: number, title: string, id: string, d: Record<string, any>): VaultSection[] {
  switch (code) {
    case 1:
      return [buildCookiesSection(id, title, d)]
    case 2:
      return [{ id, title, kind: 'execute_js', exec: summarizeExecuteJs(d) }]
    case 3:
      return [{ id, title, kind: 'fetch_proxy', record: d }]
    case 4: {
      const rows = historyRows(d.items || [])
      return [
        {
          id,
          title,
          kind: 'history',
          days: typeof d.days === 'number' ? d.days : undefined,
          count: typeof d.count === 'number' ? d.count : rows.length,
          rows,
        },
      ]
    }
    case 5:
      return [
        {
          id,
          title,
          kind: 'bookmarks',
          count: typeof d.count === 'number' ? d.count : 0,
          tree: bookmarksToTree(d.tree || []),
        },
      ]
    case 6:
    case 7:
      return [{ id, title, kind: 'clipboard_toggle', record: d }]
    case 8:
      return [{ id, title, kind: 'clipboard_toggle', record: d }]
    case 9:
      return [
        {
          id,
          title,
          kind: 'clipboard_log',
          rows: Array.isArray(d.events) ? d.events : [],
          monitor: typeof d.monitor_enabled === 'boolean' ? d.monitor_enabled : undefined,
          cleared: typeof d.cleared === 'boolean' ? d.cleared : undefined,
          count: typeof d.count === 'number' ? d.count : undefined,
        },
      ]
    case 10: {
      const { extensions, pageContext } = normalizeEnumerateRecord(d)
      return [{ id, title, kind: 'enumerate', extensions, pageContext }]
    }
    case 11: {
      const html = typeof d.html === 'string' ? d.html : ''
      const max = 8000
      return [
        {
          id,
          title,
          kind: 'dom_snapshot',
          url: typeof d.url === 'string' ? d.url : undefined,
          pageTitle: typeof d.title === 'string' ? d.title : undefined,
          timestamp: typeof d.timestamp === 'number' ? d.timestamp : undefined,
          htmlLen: html.length,
          htmlPreview: html.length > max ? `${html.slice(0, max)}\n\n…（HTML 共 ${html.length} 字符）` : html,
          htmlFull: html,
        },
      ]
    }
    case 12: {
      const rows = Array.isArray(d) ? d : []
      const tabRows = rows.length && rows.every(looksLikeTabRow) ? rows : rows
      return [{ id, title, kind: 'tabs', rows: tabRows }]
    }
    case 13:
      return [{ id, title, kind: 'navigate', record: d }]
    case 14: {
      const meta: VaultSection = {
        id,
        title,
        kind: 'screenshot_meta',
        url: typeof d.url === 'string' ? d.url : undefined,
        tab_id: typeof d.tab_id === 'number' ? d.tab_id : undefined,
        timestamp: typeof d.timestamp === 'number' ? d.timestamp : undefined,
        note: '截图预览见弹窗顶部',
      }
      return [meta]
    }
    case 15:
      return [{ id, title, kind: 'http', http: buildHttpView(d) }]
    case 22:
      return [{ id, title, kind: 'request_headers', headersView: buildRequestHeadersView(d) }]
    case 23: {
      const entries = Array.isArray(d.entries) ? d.entries : []
      return [{
        id, title, kind: 'form_capture', entries,
        count: typeof d.count === 'number' ? d.count : entries.length,
        cleared: typeof d.cleared === 'boolean' ? d.cleared : undefined,
      }]
    }
    case 21: {
      const rows = Array.isArray(d.extensions) ? d.extensions : []
      return [
        {
          id,
          title,
          kind: 'extensions_list',
          rows,
          count: typeof d.count === 'number' ? d.count : rows.length,
          total: typeof d.total === 'number' ? d.total : undefined,
          enabledOnly: typeof d.enabled_only === 'boolean' ? d.enabled_only : undefined,
        },
      ]
    }
    case 90:
    case 92:
      return [{ id, title, kind: 'self_action', record: d }]
    default:
      return [{ id, title, kind: 'json_fallback', data: d }]
  }
}

function parseChainStep(code: number, idx: number, ok: boolean | undefined, payload: unknown): VaultSection[] {
  const title = vaultSectionTitleByOpcode(code, idx, ok)
  const id = `step_${idx}_${code}`
  if (ok === false) {
    return [{ id: `${id}_err`, title, kind: 'error_block', payload }]
  }
  if (payload == null || typeof payload !== 'object') {
    return [{ id, title, kind: 'primitive', value: payload }]
  }
  const flat = normalizeChainStepPayload(payload) as Record<string, any>
  return sectionsFromOpcode(code, title, id, flat)
}

function parseFlatPayload(d: Record<string, any>): VaultSection[] {
  const out: VaultSection[] = []

  const pushUnique = (s: VaultSection) => {
    if (!out.some((x) => x.id === s.id)) out.push(s)
  }

  const shot = tryExtractScreenshot(d)
  if (shot) {
    pushUnique({
      id: 'flat_screenshot_meta',
      title: '可见区域截图',
      kind: 'screenshot_meta',
      url: shot.meta.url,
      tab_id: shot.meta.tab_id,
      timestamp: shot.meta.timestamp,
      note: '截图预览见弹窗顶部',
    })
  }

  if (Array.isArray(d.cookies)) {
    pushUnique(buildCookiesSection('flat_cookies', 'Cookies', d))
  }

  if ('request_headers' in d && d.request_headers && typeof d.request_headers === 'object') {
    pushUnique({
      id: 'flat_request_headers',
      title: '获取请求头',
      kind: 'request_headers',
      headersView: buildRequestHeadersView(d),
    })
  }

  if (
    d.result !== undefined &&
    (d.tab_url !== undefined || d.tab_id !== undefined) &&
    d.success !== undefined
  ) {
    pushUnique({
      id: 'flat_execute_js',
      title: '执行 JavaScript',
      kind: 'execute_js',
      exec: summarizeExecuteJs(d),
    })
  }

  if (typeof d.user_agent === 'string') {
    pushUnique({ id: 'flat_proxy', title: '浏览器 / 环境信息', kind: 'fetch_proxy', record: d })
  }

  if (Array.isArray(d.items) && d.items.length && typeof d.items[0] === 'object' && 'lastVisitTime' in d.items[0]) {
    const rows = historyRows(d.items)
    pushUnique({
      id: 'flat_history',
      title: '浏览历史',
      kind: 'history',
      days: typeof d.days === 'number' ? d.days : undefined,
      count: typeof d.count === 'number' ? d.count : rows.length,
      rows,
    })
  }

  if (Array.isArray(d.tree) && d.tree.length) {
    pushUnique({
      id: 'flat_bookmarks',
      title: '书签',
      kind: 'bookmarks',
      count: typeof d.count === 'number' ? d.count : 0,
      tree: bookmarksToTree(d.tree),
    })
  }

  if (Array.isArray(d.events) && (d.monitor_enabled !== undefined || d.cleared !== undefined || d.active_tabs_count !== undefined)) {
    pushUnique({
      id: 'flat_clipboard',
      title: '剪贴板日志',
      kind: 'clipboard_log',
      rows: d.events,
      monitor: d.monitor_enabled,
      cleared: d.cleared,
      count: d.count,
    })
  }

  if (
    'extensions_detected' in d ||
    'page_context' in d ||
    'extensionsDetected' in d ||
    'pageContext' in d
  ) {
    const { extensions, pageContext } = normalizeEnumerateRecord(d)
    if (extensions.length || pageContext != null) {
      pushUnique({
        id: 'flat_enumerate',
        title: '系统信息枚举',
        kind: 'enumerate',
        extensions,
        pageContext,
      })
    }
  }

  if (typeof d.html === 'string' && (typeof d.url === 'string' || typeof d.title === 'string')) {
    const html = d.html
    const max = 8000
    pushUnique({
      id: 'flat_dom',
      title: 'DOM 快照',
      kind: 'dom_snapshot',
      url: typeof d.url === 'string' ? d.url : undefined,
      pageTitle: typeof d.title === 'string' ? d.title : undefined,
      timestamp: typeof d.timestamp === 'number' ? d.timestamp : undefined,
      htmlLen: html.length,
      htmlPreview: html.length > max ? `${html.slice(0, max)}\n\n…（HTML 共 ${html.length} 字符）` : html,
      htmlFull: html,
    })
  }

  if (Array.isArray(d) && d.length && d.every(looksLikeTabRow)) {
    pushUnique({ id: 'flat_tabs', title: '标签页', kind: 'tabs', rows: d })
  } else if (Array.isArray(d.tabs) && d.tabs.every(looksLikeTabRow)) {
    pushUnique({ id: 'flat_tabs', title: '标签页', kind: 'tabs', rows: d.tabs })
  }

  if (
    d.success === true &&
    d.headers === undefined &&
    !('result' in d) &&
    (d.created_tab === true || (typeof d.tab_id === 'number' && d.tab_id > 0 && d.message === ''))
  ) {
    pushUnique({ id: 'flat_nav', title: '页面导航', kind: 'navigate', record: d })
  }

  if (d.headers !== undefined && typeof d.headers === 'object' && (d.status !== undefined || d.body !== undefined)) {
    pushUnique({ id: 'flat_http', title: 'HTTP 响应', kind: 'http', http: buildHttpView(d) })
  }

  if (Array.isArray(d.extensions) && d.extensions.length && (d.extensions[0].install_type !== undefined || d.extensions[0].may_disable !== undefined)) {
    pushUnique({
      id: 'flat_extensions',
      title: '浏览器扩展',
      kind: 'extensions_list',
      rows: d.extensions,
      count: typeof d.count === 'number' ? d.count : d.extensions.length,
      total: typeof d.total === 'number' ? d.total : undefined,
      enabledOnly: typeof d.enabled_only === 'boolean' ? d.enabled_only : undefined,
    })
  }

  if (Array.isArray(d.downloads)) {
    pushUnique({
      id: 'flat_downloads',
      title: '下载记录',
      kind: 'downloads',
      rows: d.downloads,
      count: typeof d.count === 'number' ? d.count : d.downloads.length,
      total: typeof d.total === 'number' ? d.total : undefined,
      error: typeof d.error === 'string' ? d.error : undefined,
    })
  }

  if (d.localStorage !== undefined || d.sessionStorage !== undefined) {
    pushUnique({ id: 'flat_storage', title: '存储数据', kind: 'storage', record: d })
  }

  if (Array.isArray(d.logs) && (d.count !== undefined || d.logs[0]?.initiatorType !== undefined || d.logs[0]?.name)) {
    pushUnique({
      id: 'flat_net',
      title: '网络日志',
      kind: 'network_logs',
      rows: d.logs,
      count: typeof d.count === 'number' ? d.count : d.logs.length,
      error: typeof d.error === 'string' ? d.error : undefined,
    })
  }

  if (Array.isArray(d.entries) && d.entries.length && d.entries[0].f !== undefined) {
    pushUnique({ id: 'flat_fc', title: '表单采集', kind: 'form_capture', entries: d.entries, count: d.count || d.entries.length, cleared: d.cleared })
  }

  if (d.message === 'k1' || d.message === 'k0' || d.message === 'keylogger_enabled' || d.message === 'keylogger_disabled' || d.duration !== undefined) {
    pushUnique({ id: 'flat_kl', title: '键盘记录', kind: 'keylogger', record: d })
  }

  if (typeof d.message === 'string' && (d.message === 's1' || d.message.includes('injected'))) {
    pushUnique({ id: 'flat_inj', title: '脚本注入', kind: 'inject_script', record: d })
  }

  if (out.length === 0) {
    const simpleForbidden = [
      'result',
      'cookies',
      'headers',
      'items',
      'events',
      'html',
      'user_agent',
      'tree',
      'downloads',
      'logs',
      'extensions',
      'extensions_detected',
      'chain',
      'dataUrl',
      'screenshot',
      'localStorage',
      'sessionStorage',
    ]
    const simpleOkKeys = new Set([
      'success',
      'message',
      'error',
      'tab_id',
      'created_tab',
      'note',
      'duration',
      'c',
      'detail',
      'stage',
    ])
    const dKeys = Object.keys(d)
    if (
      typeof d.success === 'boolean' &&
      !simpleForbidden.some((k) => k in d) &&
      dKeys.length > 0 &&
      dKeys.every((k) => simpleOkKeys.has(k))
    ) {
      pushUnique({
        id: 'flat_simple_ok',
        title: d.created_tab === true ? '页面导航' : '执行结果',
        kind: 'simple_ok',
        record: d,
      })
    } else {
      pushUnique({ id: 'flat_root', title: '回传数据', kind: 'json_fallback', data: d })
    }
  }

  return out
}

export function buildVaultViewModel(data: unknown): VaultViewModel {
  let imageUrl = ''
  let imageMeta: VaultImageMeta | null = null
  const sections: VaultSection[] = []
  const rawJson = safeStringify(data)
  const root = unwrapVaultRoot(data)

  if (root == null || typeof root !== 'object') {
    sections.push({ id: 'root', title: '数据', kind: 'primitive', value: root })
    return { imageUrl, imageMeta, sections, rawJson }
  }

  const d = root as Record<string, any>

  if (Array.isArray(d.chain)) {
    for (let idx = 0; idx < d.chain.length; idx++) {
      const step = d.chain[idx]
      if (!step || typeof step !== 'object') continue
      const s = step as Record<string, any>
      const code = Number(s.c)
      const img = tryExtractScreenshot(s.d)
      if (img && !imageUrl) {
        imageUrl = img.url
        imageMeta = img.meta
      }
      sections.push(...parseChainStep(code, idx, s.ok, s.d))
    }
  } else {
    sections.push(...parseFlatPayload(d))
    const img = deepFindScreenshot(d)
    if (img && !imageUrl) {
      imageUrl = img.url
      imageMeta = img.meta
    }
  }

  return { imageUrl, imageMeta, sections, rawJson }
}

export function formatVaultTime(ms: number | undefined): string {
  if (ms == null || typeof ms !== 'number') return '—'
  return new Date(ms).toLocaleString('zh-CN')
}
