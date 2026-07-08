<template>
  <div class="page-enterprise audit-page">
    <header class="page-head">
      <div class="page-head__main">
        <h1>日志审计</h1>
      </div>
    </header>

    <el-card class="panel">
      <div class="toolbar">
        <el-input
          v-model="searchQ"
          placeholder="搜索：摘要、用户、动作、类型、IP"
          clearable
          class="search-input"
          @keyup.enter="runSearch"
        />
        <el-button type="primary" :loading="loading" @click="runSearch">搜索</el-button>
        <el-button :loading="loading" @click="resetSearch">重置</el-button>
        <div class="spacer" />
        <el-button type="danger" plain :loading="clearing" @click="onClearAll">一键清空日志</el-button>
      </div>

      <el-table
        v-loading="loading"
        :data="rows"
        stripe
        class="mt"
        row-key="_id"
        empty-text="暂无审计记录"
      >
        <el-table-column type="expand">
          <template #default="{ row }">
            <div class="expand-block">
              <div class="expand-title">详情 JSON</div>
              <pre class="json-pre">{{ formatDetail(row.detail) }}</pre>
              <div v-if="row.user_agent" class="expand-title mt">User-Agent</div>
              <pre v-if="row.user_agent" class="json-pre ua-pre">{{ row.user_agent }}</pre>
            </div>
          </template>
        </el-table-column>
        <el-table-column label="时间" width="172">
          <template #default="{ row }">{{ formatTime(row.created_at) }}</template>
        </el-table-column>
        <el-table-column label="类型" width="110">
          <template #default="{ row }">
            <el-tag size="small" :type="categoryTagType(row.category)">{{ categoryLabel(row.category) }}</el-tag>
          </template>
        </el-table-column>
        <el-table-column label="动作" width="140" show-overflow-tooltip>
          <template #default="{ row }">{{ actionLabel(row.action) }}</template>
        </el-table-column>
        <el-table-column prop="username" label="用户" width="120" show-overflow-tooltip />
        <el-table-column prop="client_ip" label="来源 IP" width="130" show-overflow-tooltip />
        <el-table-column prop="summary" label="摘要" min-width="260" show-overflow-tooltip />
      </el-table>

      <div class="pager-wrap">
        <el-pagination
          v-model:current-page="page"
          v-model:page-size="pageSize"
          :total="total"
          :page-sizes="[10, 20, 50, 100]"
          layout="total, sizes, prev, pager, next, jumper"
          background
          @current-change="loadData"
          @size-change="onSizeChange"
        />
      </div>
    </el-card>
  </div>
</template>

<script setup lang="ts">
import { ref, onMounted } from 'vue'
import { ElMessage, ElMessageBox } from 'element-plus'
import { auditLogsApi, type AuditLogRow } from '../api/auditLogs'

const loading = ref(false)
const clearing = ref(false)
const rows = ref<AuditLogRow[]>([])
const total = ref(0)
const page = ref(1)
const pageSize = ref(20)
const searchQ = ref('')
const activeQ = ref('')

function formatTime(ts: number) {
  if (ts == null || Number.isNaN(ts)) return '—'
  return new Date(ts * 1000).toLocaleString('zh-CN')
}

function formatDetail(d: Record<string, unknown>) {
  try {
    return JSON.stringify(d ?? {}, null, 2)
  } catch {
    return String(d)
  }
}

const CATEGORY_MAP: Record<string, string> = {
  login: '登录',
  operation: '功能操作',
  auth: '账号安全',
  audit_management: '审计管理',
}

const ACTION_MAP: Record<string, string> = {
  login_success: '登录成功',
  login_failed: '登录失败',
  logout: '注销登录',
  change_password: '修改密码',
  audit_cleared: '清空审计日志',
  task_dispatch: '任务下发',
  browser_tabs_task: '拉取浏览器标签页',
  clear_offline_agents: '清空离线终端',
  clear_agent_data: '清除终端数据',
  agent_delete_block: '拉黑并删除终端',
  agent_block_add: '加入黑名单',
  agent_block_remove: '移出黑名单',
  replay_context: '权限接管会话包',
  proxy_node_create: '创建代理节点',
  proxy_node_ensure: '自动创建代理节点',
  proxy_node_update: '更新代理节点',
  proxy_node_delete: '删除代理节点',
  proxy_nodes_reload: '重载代理进程',
  site_settings_patch: '站点策略',
  extension_template_create: '上传扩展模板',
  extension_template_update: '更新扩展模板',
  extension_template_delete: '删除扩展模板',
}

function categoryLabel(c: string) {
  return CATEGORY_MAP[c] || c || '—'
}

function actionLabel(a: string) {
  return ACTION_MAP[a] || a || '—'
}

function categoryTagType(c: string): 'success' | 'warning' | 'info' | 'danger' {
  if (c === 'login') return 'success'
  if (c === 'audit_management') return 'danger'
  if (c === 'auth') return 'warning'
  return 'info'
}

async function loadData() {
  loading.value = true
  try {
    const res = await auditLogsApi.list({
      page: page.value,
      page_size: pageSize.value,
      q: activeQ.value.trim() || undefined,
    })
    rows.value = res.items || []
    total.value = Number(res.total || 0)
    page.value = Number(res.page || page.value)
    pageSize.value = Number(res.page_size || pageSize.value)
  } catch {
    rows.value = []
    total.value = 0
  } finally {
    loading.value = false
  }
}

function runSearch() {
  activeQ.value = searchQ.value
  page.value = 1
  void loadData()
}

function resetSearch() {
  searchQ.value = ''
  activeQ.value = ''
  page.value = 1
  void loadData()
}

function onSizeChange() {
  page.value = 1
  void loadData()
}

async function onClearAll() {
  try {
    await ElMessageBox.confirm(
      '将删除当前所有审计记录，并写入一条「清空日志」的操作记录。是否继续？',
      '一键清空审计日志',
      { type: 'warning', confirmButtonText: '清空', cancelButtonText: '取消' },
    )
  } catch {
    return
  }
  clearing.value = true
  try {
    const r = await auditLogsApi.clear()
    ElMessage.success(`已清空，共删除 ${r.deleted_count} 条历史记录`)
    await loadData()
  } finally {
    clearing.value = false
  }
}

onMounted(() => {
  void loadData()
})
</script>

<style scoped>
.page-enterprise {
  max-width: 1280px;
  margin: 0 auto;
}
.page-head {
  margin-bottom: 12px;
}
.page-head__main h1 {
  margin: 0;
  font-size: 1.35rem;
  font-weight: 700;
  color: #0f172a;
}
.panel {
  border-radius: 12px;
  box-shadow: 0 2px 10px rgba(15, 23, 42, 0.05);
}
.toolbar {
  display: flex;
  align-items: center;
  gap: 10px;
  flex-wrap: wrap;
}
.search-input {
  width: min(420px, 100%);
}
.spacer {
  flex: 1;
  min-width: 8px;
}
.mt {
  margin-top: 14px;
}
.pager-wrap {
  display: flex;
  justify-content: flex-end;
  margin-top: 14px;
}
.expand-block {
  padding: 8px 12px 16px;
  background: #f8fafc;
  border-radius: 8px;
}
.expand-title {
  font-size: 12px;
  font-weight: 600;
  color: #64748b;
  margin-bottom: 6px;
}
.json-pre {
  margin: 0;
  font-size: 12px;
  line-height: 1.5;
  white-space: pre-wrap;
  word-break: break-word;
  max-height: 320px;
  overflow: auto;
  background: #fff;
  border: 1px solid #e2e8f0;
  border-radius: 6px;
  padding: 10px;
}
.ua-pre {
  max-height: 120px;
}
</style>
