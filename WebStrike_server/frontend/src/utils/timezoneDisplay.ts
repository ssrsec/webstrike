/**
 * 展示浏览器上报的时区：优先用 UTC 偏移（与系统一致），IANA 名仅作参考。
 * getTimezoneOffset() = UTC - 本地，分钟；东八区为 -480。
 */
export function formatTimezoneOffsetLabel(offsetMinutes: number | null | undefined): string {
  if (offsetMinutes == null || Number.isNaN(Number(offsetMinutes))) return ''
  const sign = offsetMinutes <= 0 ? '+' : '-'
  const abs = Math.abs(Number(offsetMinutes))
  const h = Math.floor(abs / 60)
  const m = abs % 60
  if (m === 0) return `UTC${sign}${h}`
  return `UTC${sign}${h}:${String(m).padStart(2, '0')}`
}

export function formatAgentTimezoneLine(
  offsetMinutes: number | null | undefined,
  iana: string | null | undefined,
): string {
  const off = formatTimezoneOffsetLabel(offsetMinutes)
  const z = (iana || '').trim()
  if (off && z) return `${off}（参考 IANA: ${z}）`
  if (off) return off
  if (z) return z
  return '—'
}

/** 心跳基准间隔 → Cobalt Strike 风格单位（s / m / h / d） */
export function formatIntervalWithUnit(ms: number): string {
  const x = Math.round(Number(ms))
  if (x < 60000) {
    const s = x / 1000
    const t = Number.isInteger(s) ? String(s) : String(Math.round(s * 10) / 10).replace(/\.0$/, '')
    return `${t}s`
  }
  if (x < 3600000) {
    const m = x / 60000
    const t = Number.isInteger(m) ? String(m) : String(Math.round(m * 10) / 10).replace(/\.0$/, '')
    return `${t}m`
  }
  if (x < 86400000) {
    const h = x / 3600000
    const t = Number.isInteger(h) ? String(h) : String(Math.round(h * 10) / 10).replace(/\.0$/, '')
    return `${t}h`
  }
  const d = x / 86400000
  const t = Number.isInteger(d) ? String(d) : String(Math.round(d * 10) / 10).replace(/\.0$/, '')
  return `${t}d`
}

/** 如 5s(30%)：间隔 + 相对基准的抖动百分比（jitter 为半幅 ms，与扩展一致） */
export function formatHeartbeatJitter(base: number | null | undefined, jitter: number | null | undefined): string {
  if (base == null || Number.isNaN(Number(base))) return '—'
  const b = Number(base)
  if (b <= 0) return '—'
  const j = jitter != null && !Number.isNaN(Number(jitter)) ? Number(jitter) : 0
  const pct = Math.min(99, Math.max(0, Math.round((j / b) * 100)))
  return `${formatIntervalWithUnit(b)}(${pct}%)`
}

/** 控制台表单：毫秒 → 数值 + 单位 */
export function msToBeaconValueAndUnit(ms: number): { value: number; unit: 's' | 'm' | 'h' | 'd' } {
  const x = Math.round(ms)
  if (!x || x < 3000) return { value: 5, unit: 's' }
  const order: { unit: 'd' | 'h' | 'm' | 's'; mul: number }[] = [
    { unit: 'd', mul: 86400000 },
    { unit: 'h', mul: 3600000 },
    { unit: 'm', mul: 60000 },
    { unit: 's', mul: 1000 },
  ]
  for (const { unit, mul } of order) {
    if (x >= mul && x % mul === 0) {
      const v = x / mul
      if (v >= 1 && v <= 100000) return { value: v, unit }
    }
  }
  return { value: Math.round(x / 1000), unit: 's' }
}

export function beaconValueUnitToMs(value: number, unit: 's' | 'm' | 'h' | 'd'): number {
  const mul = { s: 1000, m: 60000, h: 3600000, d: 86400000 }[unit]
  return Math.round(Number(value) * mul)
}

/** ISO 3166-1 alpha-2 → Unicode 区旗（系统字体渲染，无外链） */
export function isoCountryCodeToFlagEmoji(code: string): string {
  let c = (code || '').trim().toUpperCase()
  if (!/^[A-Z]{2}$/.test(c)) return ''
  if (c === 'TW' || c === 'HK' || c === 'MO') c = 'CN'
  const base = 0x1f1e6 - 0x41
  return String.fromCodePoint(base + c.charCodeAt(0)) + String.fromCodePoint(base + c.charCodeAt(1))
}

/** RFC1918 / 本机，GeoIP 通常无国家结果 */
export function isLikelyPrivateOrLocalIp(ip: string | null | undefined): boolean {
  const s = (ip || '').trim()
  if (!s) return false
  if (s === '127.0.0.1' || s === '::1') return true
  if (s.startsWith('10.')) return true
  if (s.startsWith('192.168.')) return true
  const m = s.match(/^172\.(\d+)\./)
  if (m) {
    const n = parseInt(m[1], 10)
    if (n >= 16 && n <= 31) return true
  }
  return false
}

const _GEO_COUNTRY_NORMALIZE: Record<string, [string, string]> = {
  TW: ['CN', '中国'],
  HK: ['CN', '中国'],
  MO: ['CN', '中国'],
}

function geoCoreText(a: {
  ip?: string | null
  public_ip?: string | null
  geo_country?: string | null
  geo_country_name?: string | null
  geo_region?: string | null
  geo_city?: string | null
}): string {
  const rawC = (a.geo_country || '').trim().toUpperCase()
  const norm = _GEO_COUNTRY_NORMALIZE[rawC]
  const n = norm ? norm[1] : (a.geo_country_name || '').trim()
  const c = norm ? norm[0] : rawC
  const r = (a.geo_region || '').trim()
  const city = (a.geo_city || '').trim()

  /** 省/州 · 市（去重：库中常见市名与一级行政区同名） */
  const locParts: string[] = []
  const rNorm = r.toLowerCase()
  const cityNorm = city.toLowerCase()
  if (r && !(city && rNorm === cityNorm)) locParts.push(r)
  if (city) locParts.push(city)
  const locality = locParts.join(' · ')

  /** 国家放前：表格列较窄时末尾省略，仍能保留国家信息 */
  let head = ''
  if (n && c) head = `${n} (${c})`
  else if (n) head = n
  else if (c && /^[A-Z]{2}$/.test(c)) head = c

  if (head && locality) return `${head} · ${locality}`
  if (head) return head
  if (locality) return locality

  const eff = ((a.public_ip || '') as string).trim() || ((a.ip || '') as string).trim()
  if (isLikelyPrivateOrLocalIp(eff) || !eff || eff === '0.0.0.0') return '内网'
  return 'N/A'
}

/** 列表/详情：仅国家/地区名或「内网」（具体 IP 见表格列，此处不拼接连入地址） */
export function formatAgentGeoLine(a: {
  ip?: string | null
  public_ip?: string | null
  geo_country?: string | null
  geo_country_name?: string | null
  geo_region?: string | null
  geo_city?: string | null
}): string {
  return geoCoreText(a)
}

/** 用于图标：优先公网出口，否则连入 IP */
export function effectiveIpForGeoDisplay(a: {
  ip?: string | null
  public_ip?: string | null
}): string {
  const p = (a.public_ip || '').trim()
  if (p) return p
  return ((a.ip || '') as string).trim()
}
