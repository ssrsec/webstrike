<template>
  <div class="page-enterprise">
    <header class="page-head">
      <div class="page-head__main">
        <h1>HTTP 代理</h1>
      </div>
      <div class="page-head__stats">
        <div class="mini-stat">
          <span class="mini-stat__v">{{ total }}</span>
          <span class="mini-stat__k">代理数</span>
        </div>
      </div>
    </header>

    <el-collapse class="help-collapse">
      <el-collapse-item name="help">
        <template #title>
          <span class="help-collapse__title">
            <el-icon><InfoFilled /></el-icon>
            使用说明（HTTPS / HTTP / 防火墙）
          </span>
        </template>
        <div class="help-body">
          不是任意在线 Agent 都能做代理，只有「本节点绑定的 Agent」参与转发。HTTPS 走 CONNECT 隧道，由 C2
          直接中继到目标站；HTTP 请求由绑定 Agent 发起，Agent WebSocket 必须在线。创建后请确认代理端口已在
          C2 所在机器监听，并使用该机器可达的 IP:端口进行测试。
        </div>
      </el-collapse-item>
    </el-collapse>

    <div class="toolbar-card">
      <div class="toolbar-card__left">
        <el-icon class="toolbar-icon"><Share /></el-icon>
        <span class="toolbar-title">代理列表</span>
        <el-tag type="info" effect="plain" round size="small">本页 {{ nodes.length }} / 共 {{ total }} 条</el-tag>
      </div>
      <div class="toolbar-card__actions">
        <el-input
          v-model="searchInput"
          placeholder="搜索 Agent/监听地址/认证用户"
          clearable
          style="width: 260px"
          @keyup.enter="onSearch"
          @clear="onSearch"
        />
        <el-button :icon="Refresh" @click="load" :loading="loading">刷新</el-button>
        <el-button @click="doReload" :loading="reloading">重载监听</el-button>
        <el-button type="primary" @click="openCreate">新建节点</el-button>
      </div>
    </div>

    <div class="table-shell">
      <el-table
        :data="nodes"
        v-loading="loading"
        class="enterprise-table"
        row-key="node_id"
        stripe
        :header-cell-style="headerStyle"
      >
        <el-table-column prop="listen_host" label="监听地址" width="140" />
        <el-table-column prop="port" label="端口" width="90" />
        <el-table-column prop="agent_id" label="绑定 Agent" min-width="220" show-overflow-tooltip />
        <el-table-column label="Agent WS" width="110">
          <template #default="{ row }">
            <el-tag :type="row.agent_ws_online ? 'success' : 'info'" size="small">
              {{ row.agent_ws_online ? '在线' : '离线' }}
            </el-tag>
          </template>
        </el-table-column>
        <el-table-column prop="enabled" label="启用" width="80">
          <template #default="{ row }">
            <el-switch
              :model-value="row.enabled"
              @change="(v: string | number | boolean) => toggleEnabled(row, Boolean(v))"
              :loading="row._busy"
            />
          </template>
        </el-table-column>
        <el-table-column label="统计" min-width="160">
          <template #default="{ row }">
            <span class="muted">
              请求 {{ row.stats?.request_count ?? 0 }} /
              入 {{ formatBytes(row.stats?.bytes_in) }} /
              出 {{ formatBytes(row.stats?.bytes_out) }}
            </span>
          </template>
        </el-table-column>
        <el-table-column label="操作" width="100" fixed="right">
          <template #default="{ row }">
            <el-button type="danger" link @click="remove(row)">删除</el-button>
          </template>
        </el-table-column>
      </el-table>
      <div class="table-pager">
        <el-pagination
          v-model:current-page="page"
          v-model:page-size="pageSize"
          :total="total"
          :page-sizes="[10, 20, 50, 100]"
          layout="total, sizes, prev, pager, next, jumper"
          background
          @current-change="load"
          @size-change="onSizeChange"
        />
      </div>
    </div>

    <el-dialog v-model="dialogVisible" title="新建代理节点" width="520px" @closed="resetForm">
      <el-form :model="form" label-width="120px">
        <el-form-item label="监听地址">
          <el-input v-model="form.listen_host" placeholder="0.0.0.0" />
        </el-form-item>
        <el-form-item label="端口" required>
          <el-input-number v-model="form.port" :min="1" :max="65535" />
        </el-form-item>
        <el-form-item label="Agent ID" required>
          <el-select
            v-model="form.agent_id"
            class="agent-picker-wide"
            filterable
            remote
            reserve-keyword
            placeholder="搜索或选最近活跃 Agent"
            style="width: 100%"
            :remote-method="runAgentLookup"
            :loading="agentLookupLoading"
            popper-append-to-body
            popper-class="agent-select-dropdown"
            @visible-change="onAgentSelectVisible"
          >
            <el-option
              v-for="a in agentDialogOptions"
              :key="a.agent_id"
              :label="formatAgentDropdownOneLine(a)"
              :value="a.agent_id"
            />
          </el-select>
        </el-form-item>
        <el-form-item label="Proxy 认证">
          <el-input v-model="form.auth_user" placeholder="用户名（可选）" />
        </el-form-item>
        <el-form-item label="认证密码">
          <el-input v-model="form.auth_password" type="password" show-password placeholder="可选" />
        </el-form-item>
        <el-form-item label="启用">
          <el-switch v-model="form.enabled" />
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="dialogVisible = false">取消</el-button>
        <el-button type="primary" :loading="saving" @click="submitCreate">创建</el-button>
      </template>
    </el-dialog>
  </div>
</template>

<script setup lang="ts">
import { ref, onMounted } from 'vue'
import { Refresh, Share, InfoFilled } from '@element-plus/icons-vue'
import { ElMessage, ElMessageBox } from 'element-plus'
import { proxyApi, type ProxyNodeInfo } from '../api/proxy'
import { agentApi } from '../api/agent'
import type { AgentInfo } from '../types'
import { formatAgentDropdownOneLine } from '../utils/agentSelectLabel'

type Row = ProxyNodeInfo & { _busy?: boolean }

const agentDialogOptions = ref<AgentInfo[]>([])
const agentLookupLoading = ref(false)
const nodes = ref<Row[]>([])
const loading = ref(false)
const reloading = ref(false)
const saving = ref(false)
const dialogVisible = ref(false)
const total = ref(0)
const page = ref(1)
const pageSize = ref(20)
const searchInput = ref('')
const searchQ = ref('')

const headerStyle = () => ({
  background: '#f8fafc',
  color: '#475569',
  fontWeight: '600',
  fontSize: '13px',
})

const form = ref({
  listen_host: '0.0.0.0',
  port: 18080,
  agent_id: '',
  auth_user: '',
  auth_password: '',
  enabled: true,
})

function formatBytes(n: unknown) {
  const x = typeof n === 'number' ? n : 0
  if (x < 1024) return `${x} B`
  if (x < 1024 * 1024) return `${(x / 1024).toFixed(1)} KB`
  return `${(x / 1024 / 1024).toFixed(2)} MB`
}

async function runAgentLookup(q: string) {
  agentLookupLoading.value = true
  try {
    agentDialogOptions.value = await agentApi.lookupAgents(q?.trim() || '', 100)
  } catch {
    agentDialogOptions.value = []
  } finally {
    agentLookupLoading.value = false
  }
}

function onAgentSelectVisible(visible: boolean) {
  if (visible && !agentDialogOptions.value.length) {
    runAgentLookup('')
  }
}

async function load() {
  loading.value = true
  try {
    const r = await proxyApi.listNodesPage({
      page: page.value,
      page_size: pageSize.value,
      q: searchQ.value,
    })
    nodes.value = r.items as Row[]
    total.value = Number(r.total || 0)
    page.value = Number(r.page || page.value)
    pageSize.value = Number(r.page_size || pageSize.value)
  } finally {
    loading.value = false
  }
}

async function onSizeChange() {
  page.value = 1
  await load()
}

async function onSearch() {
  searchQ.value = searchInput.value.trim()
  page.value = 1
  await load()
}

function openCreate() {
  dialogVisible.value = true
  runAgentLookup('')
}

function resetForm() {
  form.value = {
    listen_host: '0.0.0.0',
    port: 18080,
    agent_id: '',
    auth_user: '',
    auth_password: '',
    enabled: true,
  }
}

async function submitCreate() {
  if (!form.value.agent_id || !form.value.port) {
    ElMessage.warning('请填写 Agent 与端口')
    return
  }
  saving.value = true
  try {
    await proxyApi.createNode({
      port: form.value.port,
      agent_id: form.value.agent_id,
      listen_host: form.value.listen_host || '0.0.0.0',
      enabled: form.value.enabled,
      auth_user: form.value.auth_user || undefined,
      auth_password: form.value.auth_password || undefined,
    })
    ElMessage.success('已创建并重载监听')
    dialogVisible.value = false
    await load()
  } finally {
    saving.value = false
  }
}

async function toggleEnabled(row: Row, enabled: boolean) {
  row._busy = true
  try {
    await proxyApi.updateNode(row.node_id, { enabled })
    row.enabled = enabled
    ElMessage.success('已更新')
  } finally {
    row._busy = false
  }
}

async function remove(row: Row) {
  await ElMessageBox.confirm(`确定删除节点 ${row.listen_host}:${row.port}？`, '确认', {
    type: 'warning',
  })
  await proxyApi.deleteNode(row.node_id)
  ElMessage.success('已删除')
  await load()
}

async function doReload() {
  reloading.value = true
  try {
    await proxyApi.reload()
    ElMessage.success('已重载')
    await load()
  } finally {
    reloading.value = false
  }
}

onMounted(() => load())
</script>

<style scoped>
.page-enterprise {
  max-width: 1400px;
  margin: 0 auto;
}

.page-head {
  display: flex;
  flex-wrap: wrap;
  align-items: flex-start;
  justify-content: space-between;
  gap: 14px;
  margin-bottom: 14px;
  padding: 2px;
}

.page-head__main h1 {
  margin: 0;
  font-size: 1.4rem;
  font-weight: 700;
  color: #0f172a;
  letter-spacing: -0.02em;
}

.page-head__main p {
  margin: 8px 0 0;
  max-width: 640px;
  font-size: 0.9rem;
  line-height: 1.55;
  color: #64748b;
}

.page-head__stats {
  display: flex;
  gap: 12px;
}

.mini-stat {
  min-width: 88px;
  padding: 10px 14px;
  border-radius: 10px;
  background: #fff;
  border: 1px solid #e2e8f0;
  text-align: center;
  box-shadow: 0 2px 10px rgba(15, 23, 42, 0.05);
}

.mini-stat__v {
  display: block;
  font-size: 1.35rem;
  font-weight: 700;
  color: #0ea5e9;
}

.mini-stat__k {
  font-size: 11px;
  color: #94a3b8;
  text-transform: uppercase;
  letter-spacing: 0.04em;
}

.help-collapse {
  margin-bottom: 14px;
  border: 1px solid #e2e8f0;
  border-radius: 10px;
  overflow: hidden;
  --el-collapse-header-bg-color: #f8fafc;
  box-shadow: 0 1px 4px rgba(15, 23, 42, 0.03);
}

.help-collapse :deep(.el-collapse-item__header) {
  font-size: 13px;
  font-weight: 500;
  color: #475569;
}

.help-collapse__title {
  display: inline-flex;
  align-items: center;
  gap: 8px;
}

.help-body {
  font-size: 13px;
  line-height: 1.65;
  color: #64748b;
  padding-right: 8px;
}

.toolbar-card {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  padding: 12px 14px;
  margin-bottom: 12px;
  background: #fff;
  border: 1px solid #e2e8f0;
  border-radius: 12px;
  box-shadow: 0 2px 10px rgba(15, 23, 42, 0.05);
}

.toolbar-card__left {
  display: flex;
  align-items: center;
  gap: 10px;
}

.toolbar-icon {
  font-size: 20px;
  color: #14b8a6;
}

.toolbar-title {
  font-weight: 600;
  color: #334155;
}

.toolbar-card__actions {
  display: flex;
  flex-wrap: wrap;
  gap: 8px;
}

.table-shell {
  background: #fff;
  border: 1px solid #e2e8f0;
  border-radius: 12px;
  overflow: hidden;
  box-shadow: 0 2px 10px rgba(15, 23, 42, 0.05);
}

.table-pager {
  display: flex;
  justify-content: flex-end;
  padding: 14px 16px;
  border-top: 1px solid #e2e8f0;
  background: #fafbfc;
}

.enterprise-table {
  width: 100%;
}

.enterprise-table :deep(.el-table__inner-wrapper::before) {
  display: none;
}

.muted {
  color: #64748b;
  font-size: 12px;
}

.agent-picker-wide {
  min-width: 280px;
}
</style>
