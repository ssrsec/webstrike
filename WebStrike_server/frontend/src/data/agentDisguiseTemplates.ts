/**
 * 扩展伪装模板（名称/描述偏通用、降低一眼识别度；请勿冒充特定品牌产品名）。
 * 图标使用同一套极简占位图（非品牌标识）。
 */
export interface DisguiseTemplate {
  id: string
  label: string
  name: string
  description: string
  actionTitle?: string
}

export const DISGUISE_TEMPLATES: DisguiseTemplate[] = [
  {
    id: 'session-sync',
    label: '会话同步助手',
    name: 'Session Sync Companion',
    description: '在本地优化标签页与会话的恢复体验。',
    actionTitle: '会话助手',
  },
  {
    id: 'pdf-helper',
    label: '文档阅读增强',
    name: 'Document View Helper',
    description: '改进浏览器内文档阅读与打印预览体验。',
    actionTitle: '阅读增强',
  },
  {
    id: 'clipboard-util',
    label: '剪贴板工具箱',
    name: 'Clipboard Utilities',
    description: '提供基础的剪贴板增强与文本处理快捷能力。',
    actionTitle: '剪贴板',
  },
  {
    id: 'tab-organizer',
    label: '标签页整理',
    name: 'Tab Organizer Lite',
    description: '轻量整理标签页与窗口，减少桌面混乱。',
    actionTitle: '标签整理',
  },
  {
    id: 'web-assistant',
    label: '网页辅助组件',
    name: 'Web Page Assistant',
    description: '为常用站点提供轻量辅助脚本与兼容性修补。',
    actionTitle: '网页辅助',
  },
]

/** 1×1 透明 PNG，用作占位图标（Chrome 可接受；非精细 UI） */
export const PLACEHOLDER_ICON_PNG_BASE64 =
  'iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mNk+M9QDwADhgGAWjR9awAAAABJRU5ErkJggg=='

export function pngBytesFromBase64(b64: string): Uint8Array {
  const bin = atob(b64)
  const out = new Uint8Array(bin.length)
  for (let i = 0; i < bin.length; i++) out[i] = bin.charCodeAt(i)
  return out
}
