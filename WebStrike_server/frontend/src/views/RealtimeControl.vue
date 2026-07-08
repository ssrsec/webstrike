<template>
  <div class="realtime page-enterprise">
    <header class="page-head">
      <div class="page-head__main">
        <h1>实时控制</h1>
      </div>
    </header>

    <el-row :gutter="16" class="rt-main-row">
      <el-col :xs="24" :lg="14" class="rt-left-col">
        <el-card class="mb">
          <template #header>
            <span>连接</span>
          </template>
          <el-form label-width="88px">
            <el-form-item label="选择 Agent">
              <div class="agent-row">
                <el-select
                  v-model="agentId"
                  class="agent-picker-wide"
                  filterable
                  remote
                  clearable
                  allow-create
                  default-first-option
                  reserve-keyword
                  placeholder="搜索或选最近活跃；亦可手动输入 ID"
                  :loading="agentLookupLoading"
                  :remote-method="runLookup"
                  popper-append-to-body
                  popper-class="agent-select-dropdown"
                  @focus="ensureAgentsLoaded"
                >
                  <el-option
                    v-for="a in agentOptions"
                    :key="a.agent_id"
                    :label="formatAgentDropdownOneLine(a)"
                    :value="a.agent_id"
                  />
                </el-select>
                <el-button :icon="Refresh" circle @click="refreshAgents" :loading="agentLookupLoading" title="刷新列表" />
              </div>
            </el-form-item>
            <el-form-item label=" ">
              <el-button v-if="!connected" type="primary" @click="connect">连接</el-button>
              <el-button v-else type="danger" @click="disconnect">断开</el-button>
              <el-tag :type="connected ? 'success' : 'info'" style="margin-left: 12px">
                {{ connected ? '已连接' : '未连接' }}
              </el-tag>
            </el-form-item>
            <el-form-item label="目标标签页">
              <div class="tab-target-row">
                <el-select
                  v-model="selectedTargetTabId"
                  filterable
                  clearable
                  placeholder="可选：指定 http(s) 页面；不选则自动挑选（扩展页/新标签页需指定）"
                  style="width: 100%; max-width: 520px"
                  :disabled="!connected"
                >
                  <el-option
                    v-for="t in targetTabOptions"
                    :key="t.id"
                    :label="formatTabOptionLabel(t)"
                    :value="t.id"
                  />
                </el-select>
                <el-button :disabled="!connected" @click="refreshTabsList">刷新列表</el-button>
              </div>
              <el-text type="info" size="small" class="tab-target-hint">
                先点「刷新列表」或到「标签页」里列出；导航 / 截图 / 点击等会带上所选标签页 ID。
              </el-text>
            </el-form-item>
          </el-form>
        </el-card>

        <el-card class="mb">
          <template #header>
            <div class="card-head">
              <span>实时画面</span>
              <el-text type="info" size="small">
                当被控浏览器没有打开任何页面的时候无法监控画面，可强制打开一个指定页面
              </el-text>
            </div>
          </template>
          <div class="live-controls live-controls--wrap">
            <el-switch
              v-model="liveMonitor"
              :disabled="!connected"
              active-text="开启画面"
              inactive-text="关闭"
              @change="onLiveToggle"
            />
            <div class="live-delay-row">
              <span class="live-label">延迟</span>
              <el-select v-model="liveIntervalMs" class="live-delay-select" :disabled="!liveMonitor || !connected">
                <el-option :value="800" label="0.8 秒" />
                <el-option :value="1500" label="1.5 秒" />
                <el-option :value="2500" label="2.5 秒" />
                <el-option :value="5000" label="5 秒" />
              </el-select>
            </div>
            <div class="live-fallback-row">
              <el-switch
                v-model="liveAutoOpenTab"
                :disabled="!connected"
                class="live-gap"
                active-text="无页时自动打开兜底页"
                inactive-text="不自动开页"
              />
              <el-input
                v-if="liveAutoOpenTab"
                v-model="liveOpenUrl"
                placeholder="兜底 URL，如 https://example.com"
                clearable
                class="live-fallback-input"
                :disabled="!connected"
              />
            </div>
            <el-text v-if="liveMonitor" type="info" size="small" class="live-meta">
              已刷新 {{ liveTickCount }} 次
            </el-text>
          </div>
          <div class="live-preview-wrap">
            <div v-if="!liveFrame" class="live-placeholder">等待开启画面监控</div>
            <el-image
              v-else
              :src="liveFrame"
              fit="contain"
              class="live-img"
              :preview-src-list="[liveFrame]"
              preview-teleported
              hide-on-click-modal
            />
          </div>
        </el-card>

        <el-card>
          <template #header>
            <div class="card-head">
              <span>实时命令（WS）</span>
              <el-text type="info" size="small">与详情页「下发任务」互补，此处基于ws实时响应</el-text>
            </div>
          </template>
          <el-tabs v-model="activeTab">
            <el-tab-pane label="标签页" name="tabs">
              <el-button :disabled="!connected" @click="refreshTabsList">列出标签页</el-button>
              <el-text type="info" size="small" style="margin-left: 8px">结果在右侧，并更新上方「目标标签页」下拉</el-text>
            </el-tab-pane>
            <el-tab-pane label="导航" name="nav">
              <el-input v-model="navUrl" placeholder="https://..." style="width: min(100%, 360px); margin-right: 8px" />
              <el-button :disabled="!connected" @click="sendNavigate">导航</el-button>
              <el-text type="info" size="small" style="display: block; margin-top: 8px">
                未选目标标签且无可用 http(s) 页时，扩展会<strong>新建标签页</strong>打开该地址。
              </el-text>
            </el-tab-pane>
            <el-tab-pane label="点击 / 填充" name="dom">
              <el-form label-width="88px" style="max-width: 560px">
                <el-form-item label=" ">
                  <el-button :disabled="!connected" type="primary" plain @click="sendListInteractive">
                    获取页面可交互元素
                  </el-button>
                  <el-text type="info" size="small" style="margin-left: 8px">在右侧表格选一行可填入选择器</el-text>
                </el-form-item>
                <el-form-item label="选择器">
                  <el-input v-model="selector" placeholder="CSS selector" />
                </el-form-item>
                <el-form-item label="填充值">
                  <el-input v-model="fillValue" placeholder="fill 时使用" />
                </el-form-item>
                <el-form-item>
                  <el-button :disabled="!connected" @click="sendClick">点击</el-button>
                  <el-button :disabled="!connected" @click="sendFill">填充</el-button>
                </el-form-item>
              </el-form>
            </el-tab-pane>
            <el-tab-pane label="截图" name="shot">
              <el-button :disabled="!connected" @click="sendScreenshotOnce">单次可见区域截图</el-button>
            </el-tab-pane>
            <el-tab-pane label="DOM" name="domsnap">
              <el-button :disabled="!connected" @click="sendGetDom">获取 DOM</el-button>
            </el-tab-pane>
            <el-tab-pane label="执行 JS" name="js">
              <el-input v-model="jsCode" type="textarea" :rows="5" placeholder="表达式，如: document.title" />
              <el-button style="margin-top: 8px" :disabled="!connected" @click="sendEvalJs">执行</el-button>
            </el-tab-pane>
          </el-tabs>
        </el-card>
      </el-col>

      <el-col :xs="24" :lg="10" class="rt-right-col">
        <el-card class="result-card">
          <template #header>
            <div class="card-head">
              <span>交互结果</span>
              <div>
                <el-button size="small" @click="clearResults">清空</el-button>
              </div>
            </div>
          </template>

          <el-empty v-if="!entries.length" description="连接后操作左侧命令，结果以卡片与表格展示（非控制台日志流）" />
          <el-scrollbar v-else class="result-scrollbar">
              <div v-for="e in entries" :key="e.id" class="entry-block">
                <div class="entry-head">
                  <el-tag :type="e.direction === 'sent' ? 'primary' : 'success'" size="small">
                    {{ e.direction === 'sent' ? '发送' : '返回' }}
                  </el-tag>
                  <span class="entry-title">{{ e.title }}</span>
                  <span class="entry-time">{{ e.time }}</span>
                </div>

                <template v-if="e.direction === 'recv'">
                  <el-alert v-if="e.ok === false" type="error" :closable="false" show-icon>
                    {{ e.errorText || '执行失败' }}
                  </el-alert>

                  <div v-if="e.screenshotUrl" class="shot-box">
                    <el-image
                      :src="e.screenshotUrl"
                      :preview-src-list="[e.screenshotUrl]"
                      fit="contain"
                      style="max-width: 100%; max-height: 240px"
                    />
                    <div v-if="e.meta?.url" class="meta-line">{{ e.meta.url }}</div>
                  </div>

                  <el-table
                    v-if="e.tabsRows?.length"
                    :data="e.tabsRows"
                    size="small"
                    stripe
                    max-height="220"
                    class="tabs-table"
                  >
                    <el-table-column prop="id" label="ID" width="56" />
                    <el-table-column prop="title" label="标题" min-width="100" show-overflow-tooltip />
                    <el-table-column prop="url" label="URL" min-width="120" show-overflow-tooltip />
                    <el-table-column prop="active" label="活动" width="56">
                      <template #default="{ row }">
                        <el-tag v-if="row.active" type="success" size="small">是</el-tag>
                        <span v-else>否</span>
                      </template>
                    </el-table-column>
                  </el-table>

                  <el-table
                    v-if="e.interactiveRows?.length"
                    :data="e.interactiveRows"
                    size="small"
                    stripe
                    max-height="240"
                    class="tabs-table interactive-table"
                    @row-click="onInteractiveRowClick"
                  >
                    <el-table-column prop="tag" label="标签" width="72" />
                    <el-table-column prop="type" label="type" width="88" show-overflow-tooltip />
                    <el-table-column prop="text" label="文案" min-width="100" show-overflow-tooltip />
                    <el-table-column prop="selector" label="选择器" min-width="140" show-overflow-tooltip />
                    <el-table-column label="" width="72" fixed="right">
                      <template #default="{ row }">
                        <el-button link type="primary" size="small" @click.stop="applySelector(row.selector)">
                          填入
                        </el-button>
                      </template>
                    </el-table-column>
                  </el-table>

                  <div v-if="e.domPreview" class="dom-box">
                    <el-collapse>
                      <el-collapse-item title="DOM / HTML（可折叠）" name="1">
                        <pre class="pre-dom">{{ e.domPreview }}</pre>
                      </el-collapse-item>
                    </el-collapse>
                  </div>

                  <div v-if="e.jsonPreview !== undefined" class="json-box">
                    <pre class="pre-json">{{ e.jsonPreview }}</pre>
                  </div>
                </template>

                <template v-else>
                  <pre class="pre-json sm">{{ e.summary }}</pre>
                </template>
              </div>
          </el-scrollbar>
        </el-card>
      </el-col>
    </el-row>
  </div>
</template>

<script setup lang="ts">
import { ref, watch, onUnmounted, onMounted, computed } from 'vue'
import { useRoute } from 'vue-router'
import { Refresh } from '@element-plus/icons-vue'
import { ElMessage } from 'element-plus'
import { wsApiUrl, HTTP_ORIGIN } from '../api/config'
import { agentApi } from '../api/agent'
import { useAuthStore } from '../store/authStore'
import type { AgentInfo } from '../types'
import { formatAgentDropdownOneLine } from '../utils/agentSelectLabel'

const route = useRoute()
const authStore = useAuthStore()

const agentOptions = ref<AgentInfo[]>([])
const agentLookupLoading = ref(false)

const agentId = ref((route.query.agent_id as string) || '')
const connected = ref(false)
/** 与 /api/v1/public/ch-cfg 的 wsOperatorPath 一致，默认 /live/o */
const wsOperatorSuffix = ref('/s/o')
const socket = ref<WebSocket | null>(null)
const activeTab = ref('tabs')
const navUrl = ref('https://example.com')
const selector = ref('button')
const fillValue = ref('')
const jsCode = ref('document.title')

interface TabRow {
  id: number
  title?: string
  url?: string
  active?: boolean
}

const tabsCache = ref<TabRow[]>([])
const selectedTargetTabId = ref<number | undefined>(undefined)
const targetTabOptions = computed(() =>
  tabsCache.value.filter((t) => {
    const u = String(t.url || '')
    return u.startsWith('http://') || u.startsWith('https://')
  }),
)

const liveAutoOpenTab = ref(false)
const liveOpenUrl = ref('https://example.com')
/** 连接时自动拉标签列表不弹 Toast */
const suppressTabsListToast = ref(false)

/** 结构化条目 */
interface ResultEntry {
  id: string
  time: string
  direction: 'sent' | 'recv'
  title: string
  summary?: string
  ok?: boolean
  errorText?: string
  screenshotUrl?: string
  meta?: Record<string, unknown>
  tabsRows?: Record<string, unknown>[]
  interactiveRows?: Record<string, unknown>[]
  domPreview?: string
  jsonPreview?: string
}

const entries = ref<ResultEntry[]>([])
const cmdByCommandId = ref<Map<string, string>>(new Map())

const liveMonitor = ref(false)
const liveIntervalMs = ref(2500)
const liveFrame = ref('')
const liveTickCount = ref(0)
const livePendingIds = ref<Set<string>>(new Set())
let liveTimer: ReturnType<typeof setInterval> | null = null


async function runLookup(q: string) {
  agentLookupLoading.value = true
  try {
    agentOptions.value = await agentApi.lookupAgents(q?.trim() || '', 100)
  } catch {
    agentOptions.value = []
  } finally {
    agentLookupLoading.value = false
  }
}

function ensureAgentsLoaded() {
  if (!agentOptions.value.length && !agentLookupLoading.value) {
    runLookup('')
  }
}

function refreshAgents() {
  runLookup('')
}

function clearResults() {
  entries.value = []
}

function formatTabOptionLabel(t: TabRow) {
  const ti = (t.title || '').slice(0, 28) || '无标题'
  const u = (t.url || '').slice(0, 48) || '—'
  return `#${t.id} ${ti} — ${u}`
}

function targetTabPayload(): Record<string, unknown> {
  const v = selectedTargetTabId.value
  if (v != null && !Number.isNaN(Number(v))) {
    const ok = targetTabOptions.value.some((t) => t.id === Number(v))
    if (!ok) {
      ElMessage.warning('所选标签页不可用（仅支持 http/https），请刷新后重选')
      selectedTargetTabId.value = undefined
      return {}
    }
    return { tab_id: Number(v) }
  }
  return {}
}

function refreshTabsList(opts?: { silent?: boolean }) {
  suppressTabsListToast.value = !!opts?.silent
  sendCmd('get_tabs', {})
}

function sendNavigate() {
  const tabPayload = targetTabPayload()
  const shouldOpenNewTab = !Object.prototype.hasOwnProperty.call(tabPayload, 'tab_id')
  sendCmd('navigate', { url: navUrl.value, ...tabPayload, ...(shouldOpenNewTab ? { new_tab: true } : {}) })
}

function sendClick() {
  sendCmd('click', { selector: selector.value, ...targetTabPayload() })
}

function sendFill() {
  sendCmd('fill', { selector: selector.value, value: fillValue.value, ...targetTabPayload() })
}

function sendScreenshotOnce() {
  const p: Record<string, unknown> = { ...targetTabPayload() }
  if (liveAutoOpenTab.value) {
    p.allow_create_fallback_tab = true
    const u = liveOpenUrl.value.trim()
    if (u) p.open_url = u
  }
  sendCmd('screenshot', p)
}

function sendGetDom() {
  sendCmd('get_dom', { ...targetTabPayload() })
}

function sendEvalJs() {
  sendCmd('eval_js', { code: jsCode.value, ...targetTabPayload() })
}

function sendListInteractive() {
  sendCmd('list_interactive', { ...targetTabPayload() })
}

function applySelector(sel: unknown) {
  if (typeof sel === 'string' && sel.trim()) {
    selector.value = sel.trim()
    ElMessage.success('已填入选择器')
  }
}

function onInteractiveRowClick(row: Record<string, unknown>) {
  applySelector(row.selector)
}

function buildUrl() {
  const id = agentId.value.trim()
  if (!id) return ''
  const jwt = (authStore.accessToken || '').trim()
  if (!jwt) {
    ElMessage.warning('请先登录后再连接实时控制')
    return ''
  }
  const params = new URLSearchParams({ agent_id: id })
  params.set('token', jwt)
  const sub = wsOperatorSuffix.value.startsWith('/') ? wsOperatorSuffix.value : `/${wsOperatorSuffix.value}`
  return wsApiUrl(`${sub}?${params.toString()}`)
}

function addEntry(e: Omit<ResultEntry, 'id' | 'time'> & { id?: string }) {
  const id = e.id || (crypto.randomUUID?.() ?? `e-${Date.now()}`)
  const time = new Date().toLocaleTimeString('zh-CN')
  entries.value.unshift({ ...e, id, time })
  if (entries.value.length > 50) entries.value.pop()
}

/** 截图无可用的 http(s) 标签页（与 Agent E10 对应） */
function humanizeScreenshotE10Message(raw: string): string {
  if (raw === 'E10' || raw.startsWith('E10:')) {
    return '当前没有可截图的网页标签：请在被控浏览器中打开任意 http/https 页面（普通网站）后再试。仅新标签页、设置页等无法截图。也可勾选「无页时自动打开兜底页」由扩展自动打开指定网址。'
  }
  return raw
}

/** 兼容 data / data.data 嵌套的截图载荷 */
function extractScreenshotPayload(data: Record<string, unknown>): Record<string, unknown> | null {
  const inner = data.data
  if (!inner || typeof inner !== 'object') return null
  const o = inner as Record<string, unknown>
  if (typeof o.dataUrl === 'string') return o
  const nested = o.data
  if (nested && typeof nested === 'object' && typeof (nested as Record<string, unknown>).dataUrl === 'string') {
    return nested as Record<string, unknown>
  }
  return null
}

function parseRecvToEntry(cmd: string, data: Record<string, unknown>): Omit<ResultEntry, 'id' | 'time'> {
  const ok = data.ok !== false
  const rawErr =
    typeof data.error === 'string' ? data.error : data.error ? String(data.error) : undefined
  const errorText =
    rawErr !== undefined && cmd === 'screenshot' ? humanizeScreenshotE10Message(rawErr) : rawErr
  const base: Omit<ResultEntry, 'id' | 'time'> = {
    direction: 'recv',
    title: `← ${cmd}`,
    ok,
    errorText,
  }

  const shotInner = cmd === 'screenshot' ? extractScreenshotPayload(data) : null
  if (shotInner && typeof shotInner.dataUrl === 'string') {
    return {
      ...base,
      screenshotUrl: shotInner.dataUrl as string,
      meta: {
        url: shotInner.url,
        tab_id: shotInner.tab_id as number | undefined,
        timestamp: shotInner.timestamp as number | undefined,
      },
    }
  }

  const inner = data.data as Record<string, unknown> | undefined

  if (cmd === 'get_tabs' && Array.isArray(inner)) {
    const tabsRows = (inner as Record<string, unknown>[]).map((t) => ({
      id: t.id,
      title: t.title,
      url: t.url,
      active: t.active,
    }))
    return { ...base, tabsRows }
  }

  if (cmd === 'get_dom' && inner && typeof inner.html === 'string') {
    const html = inner.html as string
    const domPreview = html.length > 12000 ? `${html.slice(0, 12000)}\n\n… 已截断，共 ${html.length} 字符` : html
    return { ...base, domPreview }
  }

  if (cmd === 'list_interactive' && inner && Array.isArray((inner as { items?: unknown }).items)) {
    const items = (inner as { items: Record<string, unknown>[]; tab_url?: string; tab_title?: string }).items
    return {
      ...base,
      interactiveRows: items,
      meta: {
        tab_url: (inner as { tab_url?: string }).tab_url,
        tab_title: (inner as { tab_title?: string }).tab_title,
      },
    }
  }

  if (cmd === 'eval_js') {
    try {
      base.jsonPreview = JSON.stringify(inner ?? data, null, 2)
    } catch {
      base.jsonPreview = String(inner ?? data)
    }
    return { ...base }
  }

  if (cmd === 'navigate' || cmd === 'click' || cmd === 'fill') {
    try {
      base.jsonPreview = JSON.stringify(inner ?? data, null, 2)
    } catch {
      base.jsonPreview = String(inner ?? data)
    }
    return { ...base }
  }

  try {
    base.jsonPreview = JSON.stringify(data, null, 2)
  } catch {
    base.jsonPreview = String(data)
  }
  return { ...base }
}

function handleWsMessage(raw: string) {
  let data: Record<string, unknown>
  try {
    data = JSON.parse(raw) as Record<string, unknown>
  } catch {
    addEntry({
      direction: 'recv',
      title: '← 非 JSON',
      ok: false,
      jsonPreview: raw.slice(0, 8000),
    })
    return
  }

  const typ = data.type as string

  if (typ === 'error') {
    addEntry({
      direction: 'recv',
      title: '← 错误',
      ok: false,
      errorText: String(data.message || data),
    })
    return
  }

  if (typ === 'realtime_result') {
    const command_id = String(data.command_id || '')

    if (livePendingIds.value.has(command_id)) {
      livePendingIds.value.delete(command_id)
      cmdByCommandId.value.delete(command_id)
      const inner = extractScreenshotPayload(data)
      if (data.ok !== false && inner && typeof inner.dataUrl === 'string') {
        liveFrame.value = inner.dataUrl as string
        liveTickCount.value++
      } else if (data.ok === false) {
        const raw = typeof data.error === 'string' ? data.error : '定时截图失败'
        const err = humanizeScreenshotE10Message(raw)
        addEntry({ direction: 'recv', title: '← 实时画面', ok: false, errorText: err })
      } else {
        addEntry({
          direction: 'recv',
          title: '← 实时画面',
          ok: false,
          errorText: '回传格式异常（缺 dataUrl）',
        })
      }
      return
    }

    const cmd = cmdByCommandId.value.get(command_id) || 'unknown'
    cmdByCommandId.value.delete(command_id)

    if (cmd === 'get_tabs') {
      if (data.ok !== false) {
        const inner = data.data as unknown
        if (Array.isArray(inner)) {
          tabsCache.value = inner
            .filter((x): x is TabRow => {
              const o = x as { id?: unknown }
              return o != null && typeof o.id === 'number'
            })
            .map((x) => ({
              id: (x as TabRow).id,
              title: (x as TabRow).title,
              url: (x as TabRow).url,
              active: (x as TabRow).active,
            }))
          if (
            selectedTargetTabId.value != null &&
            !tabsCache.value.some((t) => t.id === selectedTargetTabId.value)
          ) {
            selectedTargetTabId.value = undefined
          }
          if (!suppressTabsListToast.value) {
            ElMessage.success(`已加载 ${targetTabOptions.value.length} 个可控标签页`)
          }
        }
      }
      suppressTabsListToast.value = false
    }

    addEntry(parseRecvToEntry(cmd, data))
    return
  }

  addEntry({
    direction: 'recv',
    title: `← ${typ || '消息'}`,
    summary: typ ? `类型 ${typ}` : undefined,
    jsonPreview: JSON.stringify(data, null, 2),
  })
}

function connect() {
  if (!agentId.value.trim()) {
    ElMessage.warning('请选择或输入 Agent')
    return
  }
  stopLiveTimer()
  disconnectWsOnly()
  const url = buildUrl()
  if (!url) return
  const ws = new WebSocket(url)
  socket.value = ws
  ws.onopen = () => {
    connected.value = true
    addEntry({ direction: 'sent', title: '系统', summary: 'WebSocket 已连接' })
    if (liveMonitor.value) startLiveTimer()
  }
  ws.onclose = () => {
    connected.value = false
    stopLiveTimer()
    socket.value = null
  }
  ws.onerror = () => {}
  ws.onmessage = (ev) => handleWsMessage(ev.data)
}

function disconnectWsOnly() {
  if (socket.value) {
    socket.value.onclose = null
    socket.value.close()
    socket.value = null
  }
  connected.value = false
}

function disconnect() {
  stopLiveTimer()
  liveFrame.value = ''
  liveTickCount.value = 0
  disconnectWsOnly()
}

function sendCmd(cmd: string, payload: Record<string, unknown>, opts?: { forLive?: boolean }) {
  if (!socket.value || socket.value.readyState !== WebSocket.OPEN) {
    ElMessage.warning('未连接')
    return
  }
  const command_id =
    typeof crypto !== 'undefined' && crypto.randomUUID
      ? crypto.randomUUID()
      : `cmd-${Date.now()}-${Math.random().toString(36).slice(2)}`

  cmdByCommandId.value.set(command_id, cmd)
  if (opts?.forLive) {
    livePendingIds.value.add(command_id)
  }

  const msg = { type: 'realtime_command', command_id, cmd, payload }
  socket.value.send(JSON.stringify(msg))
  const summary = JSON.stringify(msg, null, 2)
  if (!opts?.forLive) {
    addEntry({
      direction: 'sent',
      title: `→ ${cmd}`,
      summary,
    })
  }
}

function sendLiveScreenshot() {
  if (!connected.value || !liveMonitor.value) return
  const p: Record<string, unknown> = { ...targetTabPayload() }
  if (liveAutoOpenTab.value) {
    p.allow_create_fallback_tab = true
    const u = liveOpenUrl.value.trim()
    if (u) p.open_url = u
  }
  sendCmd('screenshot', p, { forLive: true })
}

function startLiveTimer() {
  stopLiveTimer()
  sendLiveScreenshot()
  liveTimer = setInterval(sendLiveScreenshot, liveIntervalMs.value)
}

function stopLiveTimer() {
  if (liveTimer) {
    clearInterval(liveTimer)
    liveTimer = null
  }
  livePendingIds.value.clear()
}

function onLiveToggle() {
  if (liveMonitor.value && connected.value) {
    liveTickCount.value = 0
    addEntry({ direction: 'sent', title: '系统', summary: '已开启实时画面' })
    startLiveTimer()
  } else {
    addEntry({ direction: 'sent', title: '系统', summary: '已关闭实时画面' })
    stopLiveTimer()
  }
}

watch(liveIntervalMs, () => {
  if (liveMonitor.value && connected.value) startLiveTimer()
})

onUnmounted(() => {
  stopLiveTimer()
  disconnect()
})

onMounted(async () => {
  try {
    const r = await fetch(`${HTTP_ORIGIN}/api/v1/public/ch-cfg`)
    if (r.ok) {
      const j = (await r.json()) as { wsOperatorPath?: string }
      if (j.wsOperatorPath && typeof j.wsOperatorPath === 'string') {
        wsOperatorSuffix.value = j.wsOperatorPath.startsWith('/')
          ? j.wsOperatorPath
          : `/${j.wsOperatorPath}`
      }
    }
  } catch {
    /* 使用默认 /live/o */
  }
  await runLookup('')
  const qid = ((route.query.agent_id as string) || '').trim()
  if (qid && !agentOptions.value.some((a) => a.agent_id === qid)) {
    try {
      const one = await agentApi.getAgentOne(qid)
      agentOptions.value = [one, ...agentOptions.value.filter((a) => a.agent_id !== qid)]
    } catch {
      /* 路由带入的 ID 可能尚未入库 */
    }
  }
})
</script>

<style scoped>
.realtime {
  max-width: 1320px;
  margin: 0 auto;
  padding-bottom: 24px;
}

.page-head {
  margin-bottom: 12px;
  padding: 2px;
}

.page-head__main h1 {
  margin: 0;
  font-size: 1.35rem;
  font-weight: 700;
  color: #0f172a;
  letter-spacing: -0.02em;
}

.page-head__main p {
  margin: 8px 0 0;
  max-width: 720px;
  font-size: 0.9rem;
  line-height: 1.5;
  color: #64748b;
}
.mb {
  margin-bottom: 16px;
}
.agent-row {
  display: flex;
  align-items: center;
  gap: 8px;
  flex-wrap: nowrap;
}
.opt-tag {
  margin-left: 8px;
}
.label-help {
  margin-left: 4px;
  vertical-align: middle;
  cursor: help;
  color: var(--el-text-color-secondary);
}
.agent-picker-wide {
  flex: 1;
  min-width: 320px;
}
.card-head {
  display: flex;
  flex-direction: column;
  align-items: flex-start;
  gap: 4px;
}
@media (min-width: 768px) {
  .card-head {
    flex-direction: row;
    align-items: center;
    justify-content: space-between;
  }
}
.tab-target-row {
  display: flex;
  align-items: center;
  flex-wrap: wrap;
  gap: 8px;
  width: 100%;
}
.tab-target-hint {
  display: block;
  margin-top: 6px;
  line-height: 1.45;
}
.live-controls {
  display: flex;
  align-items: center;
  flex-wrap: wrap;
  gap: 10px;
  margin-bottom: 12px;
}
.live-controls--wrap {
  align-items: flex-start;
}
.live-delay-row {
  display: inline-flex;
  align-items: center;
  gap: 8px;
}
.live-label {
  color: var(--el-text-color-secondary);
  font-size: 13px;
}
.live-delay-select {
  width: 110px;
}
.live-fallback-row {
  display: inline-flex;
  align-items: center;
  gap: 8px;
  flex-wrap: wrap;
}
.live-fallback-input {
  width: min(100%, 320px);
}
.live-gap {
  margin-left: 8px;
  color: var(--el-text-color-secondary);
  font-size: 13px;
}
.live-meta {
  margin-left: 8px;
}
.live-preview-wrap {
  min-height: 200px;
  background: #f8fafc;
  border-radius: 10px;
  border: 1px solid #e2e8f0;
  display: flex;
  align-items: center;
  justify-content: center;
  overflow: hidden;
}
.live-placeholder {
  color: var(--el-text-color-secondary);
  padding: 24px;
  text-align: center;
}
.live-img {
  max-width: 100%;
  max-height: 420px;
  object-fit: contain;
  vertical-align: middle;
}
/* 与左侧三卡片总高度对齐：列等高 */
.rt-main-row.el-row {
  display: flex;
  align-items: stretch;
}
.rt-left-col {
  display: flex;
  flex-direction: column;
  gap: 16px;
}
.rt-left-col .mb {
  margin-bottom: 0 !important;
}
.rt-right-col {
  display: flex;
  flex-direction: column;
  min-height: 100%;
}
.result-card {
  flex: 1;
  min-height: 0;
  display: flex;
  flex-direction: column;
}
.result-card :deep(.el-card__body) {
  flex: 1;
  min-height: 0;
  display: flex;
  flex-direction: column;
}
.result-scrollbar {
  flex: 1;
  min-height: 0;
  max-height: none;
}
.result-scrollbar :deep(.el-scrollbar__wrap) {
  max-height: calc(100vh - 200px);
}
.entry-block {
  padding: 10px 0;
  border-bottom: 1px solid var(--el-border-color-lighter);
}
.entry-block:last-child {
  border-bottom: none;
}
.entry-head {
  display: flex;
  align-items: center;
  gap: 8px;
  flex-wrap: wrap;
  margin-bottom: 8px;
}
.entry-title {
  font-weight: 600;
}
.entry-time {
  margin-left: auto;
  font-size: 12px;
  color: var(--el-text-color-secondary);
}
.shot-box {
  margin-top: 8px;
}
.meta-line {
  font-size: 12px;
  color: var(--el-text-color-secondary);
  margin-top: 6px;
  word-break: break-all;
}
.tabs-table {
  margin-top: 8px;
  width: 100%;
}
.interactive-table :deep(.el-table__row) {
  cursor: pointer;
}
.dom-box,
.json-box {
  margin-top: 8px;
}
.pre-dom,
.pre-json {
  margin: 0;
  padding: 10px;
  background: var(--el-fill-color-light);
  border-radius: 6px;
  font-size: 12px;
  overflow: auto;
  max-height: 280px;
  white-space: pre-wrap;
  word-break: break-word;
}
.pre-json.sm {
  max-height: 160px;
}
.raw-box {
  max-height: calc(100vh - 200px);
  overflow: auto;
  background: #1e1e1e;
  color: #d4d4d4;
  padding: 12px;
  border-radius: 8px;
  font-size: 12px;
}
.raw-line {
  margin: 0 0 6px;
  white-space: pre-wrap;
  word-break: break-all;
}

</style>
