/**
 * 扩展模板列表图标：后端可能存 PNG/JPEG/WebP/SVG，旧数据无 icon_mime 时本地嗅探。
 */
export function sniffImageMimeFromBase64(b64: string): string {
  const s = b64.replace(/\s/g, '')
  if (!s.length) return 'image/png'
  if (s.startsWith('PHN2Zy') || s.startsWith('PD94bWwg')) {
    return 'image/svg+xml'
  }
  try {
    const raw = atob(s.slice(0, 48))
    const u = new Uint8Array(raw.length)
    for (let i = 0; i < raw.length; i++) u[i] = raw.charCodeAt(i)
    if (u.length >= 8 && u[0] === 0x89 && u[1] === 0x50 && u[2] === 0x4e && u[3] === 0x47) {
      return 'image/png'
    }
    if (u.length >= 3 && u[0] === 0xff && u[1] === 0xd8 && u[2] === 0xff) {
      return 'image/jpeg'
    }
    if (u.length >= 6 && u[0] === 0x47 && u[1] === 0x49 && u[2] === 0x46) {
      return 'image/gif'
    }
    if (u.length >= 12 && u[0] === 0x52 && u[1] === 0x49 && u[2] === 0x46 && u[3] === 0x46) {
      return 'image/webp'
    }
  } catch {
    /* ignore */
  }
  return 'image/png'
}

export function extensionTemplateIconDataUrl(
  iconBase64: string | null | undefined,
  iconMime?: string | null,
): string {
  if (!iconBase64 || !String(iconBase64).trim()) return ''
  const b64 = String(iconBase64).trim()
  const mime =
    iconMime && String(iconMime).trim()
      ? String(iconMime).trim()
      : sniffImageMimeFromBase64(b64)
  return `data:${mime};base64,${b64}`
}
