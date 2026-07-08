import type { AgentInfo } from '../types'

/**
 * 全局统一：Agent 下拉展示「序号 - 备注(若有) - IP - 系统」
 */
export function formatAgentDropdownLabel(a: AgentInfo): string {
  const seq = a.seq != null ? `#${a.seq}` : '—'
  const remark = (a.remark && String(a.remark).trim()) ? String(a.remark).trim().slice(0, 48) : ''
  const ip = (a.ip && String(a.ip).trim()) || '—'
  const os = (a.os && String(a.os).trim()) || '—'
  return remark ? `${seq} - ${remark} - ${ip} - ${os}` : `${seq} - ${ip} - ${os}`
}

/** 副标题：短 ID + 在线状态（用于 option 内第二行） */
export function formatAgentDropdownSub(a: AgentInfo): string {
  const id = a.agent_id || ''
  const short = id.length > 14 ? `${id.slice(0, 8)}…${id.slice(-4)}` : id
  return `${short} · ${a.is_online ? '在线' : '离线'}`
}

/** 单行展示：主信息 + 短 ID + 在线状态（适合窄下拉、避免多行截断） */
export function formatAgentDropdownOneLine(a: AgentInfo): string {
  return `${formatAgentDropdownLabel(a)} · ${formatAgentDropdownSub(a)}`
}
