<template>
  <div class="page-enterprise">
    <header class="page-head">
      <div class="page-head__main">
        <h1>Agent 管理</h1>
      </div>
      <div class="page-head__stats">
        <div class="mini-stat">
          <span class="mini-stat__v">{{ statTotal }}</span>
          <span class="mini-stat__k">总计</span>
        </div>
        <div class="mini-stat mini-stat--ok">
          <span class="mini-stat__v">{{ statOnline }}</span>
          <span class="mini-stat__k">在线</span>
        </div>
        <div class="mini-stat mini-stat--muted">
          <span class="mini-stat__v">{{ statOffline }}</span>
          <span class="mini-stat__k">离线</span>
        </div>
      </div>
    </header>

    <el-tabs v-model="activeTab" @tab-change="onTabChange" class="agent-tabs">
      <el-tab-pane label="全部" name="all" />
      <el-tab-pane label="在线" name="online" />
      <el-tab-pane label="离线" name="offline" />
      <el-tab-pane label="黑名单" name="blocklist" />
    </el-tabs>

    <div class="toolbar-card">
      <div class="toolbar-card__left">
        <el-icon class="toolbar-icon"><Monitor /></el-icon>
        <span class="toolbar-title">终端列表</span>
        <el-tag type="info" effect="plain" round size="small">
          本页 {{ agents.length }} / 共 {{ total }} 条
        </el-tag>
      </div>
      <div class="toolbar-card__actions">
        <el-input
          v-model="searchInput"
          placeholder="搜索 agent_id / 备注 / 出口IP"
          clearable
          style="width: 260px"
          @keyup.enter="onSearch"
          @clear="onSearch"
        />
        <el-button
          v-if="activeTab === 'blocklist'"
          type="primary"
          @click="openAddBlocklist"
        >
          手动加入
        </el-button>
        <el-button
          v-if="activeTab === 'offline' || activeTab === 'all'"
          :icon="Delete"
          @click="clearOfflineAgents"
          :loading="clearing"
        >
          清空离线
        </el-button>
        <el-button type="primary" :icon="Refresh" @click="refresh" :loading="loading">
          刷新
        </el-button>
      </div>
    </div>

    <div class="table-shell">
      <el-table
        :data="agents"
        v-loading="loading"
        class="enterprise-table"
        row-key="agent_id"
        stripe
        :header-cell-style="headerStyle"
      >
        <el-table-column label="备注" min-width="100" show-overflow-tooltip>
          <template #default="{ row }">
            <span class="link-cell" @click="goDetail(row.agent_id)">{{ row.remark || '—' }}</span>
          </template>
        </el-table-column>
        <el-table-column label="出口IP" width="140">
          <template #default="{ row }">
            <span class="link-cell" @click="goDetail(row.agent_id)">{{ row.public_ip?.trim() || '—' }}</span>
          </template>
        </el-table-column>
        <el-table-column
          label="地理位置"
          class-name="agent-list-col-geo"
          min-width="200"
          width="280"
        >
          <template #default="{ row }">
            <GeoDisplayCell :agent="row" wrap clickable @navigate="goDetail(row.agent_id)" />
          </template>
        </el-table-column>
        <el-table-column prop="os" label="系统" width="110" />
        <el-table-column prop="browser" label="浏览器" width="130" show-overflow-tooltip />
        <el-table-column label="扩展名称" min-width="132" width="168" show-overflow-tooltip>
          <template #default="{ row }">
            <span class="link-cell ext-name-col" @click="goDetail(row.agent_id)">
              {{ row.extension_name?.trim() || '—' }}
            </span>
          </template>
        </el-table-column>
        <el-table-column label="状态" width="100" align="center">
          <template #default="{ row }">
            <el-tag :type="row.is_online ? 'success' : 'info'" effect="light" round size="small">
              {{ row.is_online ? '在线' : '离线' }}
            </el-tag>
          </template>
        </el-table-column>
        <el-table-column label="初始上线" width="168">
          <template #default="{ row }">
            {{ formatTime(row.created_at || row.last_seen) }}
          </template>
        </el-table-column>
        <el-table-column label="最后活跃" width="168">
          <template #default="{ row }">
            {{ formatTime(row.last_seen) }}
          </template>
        </el-table-column>
        <el-table-column label="心跳抖动" width="120" align="center">
          <template #default="{ row }">
            <span class="link-cell" @click="goDetail(row.agent_id)">{{ jitterLine(row) }}</span>
          </template>
        </el-table-column>
        <el-table-column label="操作" width="72" fixed="right" align="center">
          <template #default="{ row }">
            <el-dropdown trigger="click" @command="(c: string) => onRowCommand(c, row)">
              <el-button text circle :icon="MoreFilled" title="更多" />
              <template #dropdown>
                <el-dropdown-menu>
                  <el-dropdown-item v-if="activeTab !== 'blocklist'" command="detail">详情</el-dropdown-item>
                  <el-dropdown-item v-if="activeTab !== 'blocklist'" command="remark">备注</el-dropdown-item>
                  <el-dropdown-item
                    v-if="activeTab === 'blocklist'"
                    command="unblock"
                    divided
                  >
                    解除
                  </el-dropdown-item>
                  <el-dropdown-item
                    v-if="activeTab !== 'blocklist'"
                    command="delete"
                    divided
                  >
                    拉黑
                  </el-dropdown-item>
                </el-dropdown-menu>
              </template>
            </el-dropdown>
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
          @current-change="loadPage"
          @size-change="onSizeChange"
        />
      </div>
    </div>

    <el-dialog v-model="remarkDialogVisible" title="终端备注" width="480px" destroy-on-close @closed="remarkTargetId = ''">
      <el-input v-model="remarkDraft" type="textarea" :rows="3" placeholder="仅控制台可见" maxlength="500" show-word-limit />
      <template #footer>
        <el-button @click="remarkDialogVisible = false">取消</el-button>
        <el-button type="primary" :loading="remarkSaving" @click="saveRemark">保存</el-button>
      </template>
    </el-dialog>

    <el-dialog
      v-model="addBlocklistVisible"
      title="加入黑名单"
      width="520px"
      @closed="onAddBlocklistClosed"
    >
      <el-select
        v-model="addBlocklistId"
        class="blocklist-agent-select"
        filterable
        remote
        clearable
        allow-create
        default-first-option
        reserve-keyword
        placeholder="下拉选择或输入 agent_id"
        :remote-method="runBlocklistLookup"
        :loading="blocklistLookupLoading"
        style="width: 100%"
      >
        <el-option
          v-for="a in blocklistPickerOptions"
          :key="a.agent_id"
          :label="formatAgentDropdownOneLine(a)"
          :value="a.agent_id"
        />
      </el-select>
      <template #footer>
        <el-button @click="addBlocklistVisible = false">取消</el-button>
        <el-button type="primary" :loading="addBlocklistLoading" @click="submitAddBlocklist">确定</el-button>
      </template>
    </el-dialog>
  </div>
</template>

<script setup lang="ts">
import { computed, onMounted, onUnmounted, ref } from 'vue'
import { useRouter } from 'vue-router'
import { storeToRefs } from 'pinia'
import { Refresh, Delete, Monitor, MoreFilled } from '@element-plus/icons-vue'
import { useAgentStore } from '../store/agentStore'
import { agentApi } from '../api/agent'
import { blocklistApi } from '../api/blocklist'
import { ElMessage, ElMessageBox } from 'element-plus'
import { proxyApi, type StatsSummary } from '../api/proxy'
import type { AgentInfo } from '../types'
import { formatHeartbeatJitter } from '../utils/timezoneDisplay'
import { formatAgentDropdownOneLine } from '../utils/agentSelectLabel'
import GeoDisplayCell from '../components/GeoDisplayCell.vue'

const router = useRouter()
const agentStore = useAgentStore()
const { agents, total, page, pageSize, loading } = storeToRefs(agentStore)
const clearing = ref(false)
const activeTab = ref<'all' | 'online' | 'offline' | 'blocklist'>('all')
const statsSummary = ref<StatsSummary | null>(null)
const searchInput = ref('')
const searchQ = ref('')
const addBlocklistVisible = ref(false)
const addBlocklistId = ref('')
const addBlocklistLoading = ref(false)
const blocklistPickerOptions = ref<AgentInfo[]>([])
const blocklistLookupLoading = ref(false)

const remarkDialogVisible = ref(false)
const remarkTargetId = ref('')
const remarkDraft = ref('')
const remarkSaving = ref(false)

const statTotal = computed(() => statsSummary.value?.agents_total ?? total.value)
const statOnline = computed(() => statsSummary.value?.agents_online ?? 0)
const statOffline = computed(() => Math.max(0, statTotal.value - statOnline.value))

const headerStyle = () => ({
  background: '#f8fafc',
  color: '#475569',
  fontWeight: '600',
  fontSize: '13px',
})

const formatTime = (timestamp: number) => {
  return new Date(timestamp * 1000).toLocaleString('zh-CN')
}

function jitterLine(row: AgentInfo) {
  return formatHeartbeatJitter(row.hb_base_ms, row.hb_jitter_ms)
}

let listPollTimer: ReturnType<typeof setInterval> | null = null

async function loadPage() {
  const isBlocklist = activeTab.value === 'blocklist'
  const isOnline = activeTab.value === 'online'
  const isOffline = activeTab.value === 'offline'
  
  await agentStore.fetchAgentsPage({
    page: page.value,
    page_size: pageSize.value,
    online_only: isOnline,
    offline_only: isOffline,
    blocklist_only: isBlocklist,
    q: searchQ.value,
  })
}

async function onSizeChange() {
  page.value = 1
  await loadPage()
}

async function onTabChange() {
  page.value = 1
  await loadPage()
}

async function onSearch() {
  searchQ.value = searchInput.value.trim()
  page.value = 1
  await loadPage()
}

const refresh = async () => {
  try {
    const [stats] = await Promise.all([
      proxyApi.statsSummary().catch(() => null),
      loadPage(),
    ])
    statsSummary.value = stats
    ElMessage.success('刷新成功')
  } catch {
    ElMessage.error('刷新失败')
  }
}

function goDetail(agentId: string) {
  router.push(`/agents/${agentId}`)
}

function onRowCommand(cmd: string, row: AgentInfo) {
  if (cmd === 'detail') {
    goDetail(row.agent_id)
    return
  }
  if (cmd === 'remark') {
    remarkTargetId.value = row.agent_id
    remarkDraft.value = (row.remark as string) || ''
    remarkDialogVisible.value = true
    return
  }
  if (cmd === 'delete') {
    handleDelete(row.agent_id)
  }
  if (cmd === 'unblock') {
    handleUnblock(row.agent_id)
  }
}

async function saveRemark() {
  if (!remarkTargetId.value) return
  remarkSaving.value = true
  try {
    await agentApi.patchAgentRemark(remarkTargetId.value, remarkDraft.value)
    ElMessage.success('备注已保存')
    remarkDialogVisible.value = false
    await loadPage()
  } catch {
    ElMessage.error('保存失败')
  } finally {
    remarkSaving.value = false
  }
}

const handleDelete = async (agentId: string) => {
  try {
    await ElMessageBox.confirm(
      '确定拉黑此终端吗？将从列表移除并写入黑名单，扩展将停止上报（不会自动从浏览器卸载）；可在「黑名单」中解除。',
      '确认拉黑',
      {
        confirmButtonText: '确定',
        cancelButtonText: '取消',
        type: 'warning',
      },
    )

    await agentApi.deleteAgent(agentId)
    ElMessage.success('已拉黑')
    await refresh()
  } catch (error: unknown) {
    if (error !== 'cancel') {
      const msg = error instanceof Error ? error.message : '未知错误'
      ElMessage.error('拉黑失败: ' + msg)
    }
  }
}

const clearOfflineAgents = async () => {
  try {
    await ElMessageBox.confirm(
      '确定要清空所有离线 Agent 吗？这将删除所有离线 Agent 及其任务和数据（不写入黑名单）。',
      '确认清空',
      {
        confirmButtonText: '确定',
        cancelButtonText: '取消',
        type: 'warning',
      },
    )

    clearing.value = true
    const result = await agentApi.clearOfflineAgents()
    ElMessage.success(result.message || `已清空 ${result.deleted_agents} 个离线 Agent`)
    await refresh()
  } catch (error: unknown) {
    if (error !== 'cancel') {
      const msg = error instanceof Error ? error.message : '未知错误'
      ElMessage.error('清空失败: ' + msg)
    }
  } finally {
    clearing.value = false
  }
}

async function runBlocklistLookup(q: string) {
  blocklistLookupLoading.value = true
  try {
    blocklistPickerOptions.value = await agentApi.lookupAgents(q?.trim() || '', 120)
  } catch {
    blocklistPickerOptions.value = []
  } finally {
    blocklistLookupLoading.value = false
  }
}

function onAddBlocklistClosed() {
  addBlocklistId.value = ''
  blocklistPickerOptions.value = []
}

function openAddBlocklist() {
  addBlocklistId.value = ''
  addBlocklistVisible.value = true
  void runBlocklistLookup('')
}

async function submitAddBlocklist() {
  const id = addBlocklistId.value.trim()
  if (!id) {
    ElMessage.warning('请输入 agent_id')
    return
  }
  addBlocklistLoading.value = true
  try {
    await blocklistApi.add(id)
    ElMessage.success('已加入黑名单')
    addBlocklistVisible.value = false
    await refresh()
  } catch {
    /* axios 拦截 */
  } finally {
    addBlocklistLoading.value = false
  }
}

async function handleUnblock(agentId: string) {
  try {
    await ElMessageBox.confirm(`确定解除对「${agentId}」的拉黑吗？`, '确认', {
      type: 'warning',
      confirmButtonText: '解除',
      cancelButtonText: '取消',
    })
    const r = await blocklistApi.remove(agentId)
    if (r.removed) ElMessage.success('已解除')
    else ElMessage.info('记录不存在或已删除')
    await refresh()
  } catch (e) {
    if (e !== 'cancel') ElMessage.error('操作失败')
  }
}

onMounted(() => {
  refresh()
  listPollTimer = setInterval(() => {
    void loadPage()
  }, 8000)
})

onUnmounted(() => {
  if (listPollTimer != null) {
    clearInterval(listPollTimer)
    listPollTimer = null
  }
})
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
  padding: 2px 2px 4px;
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
  max-width: 520px;
  font-size: 0.9rem;
  line-height: 1.5;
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
  color: #0f172a;
}

.mini-stat__k {
  font-size: 11px;
  color: #94a3b8;
  text-transform: uppercase;
  letter-spacing: 0.04em;
}

.mini-stat--ok .mini-stat__v {
  color: #059669;
}

.mini-stat--muted .mini-stat__v {
  color: #64748b;
}

.agent-tabs {
  margin-bottom: 12px;
  background: #fff;
  border: 1px solid #e2e8f0;
  border-radius: 12px;
  padding: 8px 16px 0;
  box-shadow: 0 2px 10px rgba(15, 23, 42, 0.05);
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
  color: #0ea5e9;
}

.toolbar-title {
  font-weight: 600;
  color: #334155;
}

.toolbar-card__actions {
  display: flex;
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

/* 自定义单元格（如出口 IP 等单行）收缩；地理位置列单独放开以支持多行全量 */
.enterprise-table :deep(.el-table__cell .cell) {
  overflow: hidden;
}

.enterprise-table :deep(.agent-list-col-geo .cell) {
  overflow: visible;
  white-space: normal;
}

.enterprise-table :deep(.el-table__inner-wrapper::before) {
  display: none;
}

.seq-cell {
  font-weight: 700;
  color: #0ea5e9;
}

.link-cell {
  cursor: pointer;
  color: #0ea5e9;
}
.link-cell:hover {
  text-decoration: underline;
}

.mono {
  font-family: ui-monospace, SFMono-Regular, Menlo, Monaco, Consolas, monospace;
  font-size: 12px;
  color: #334155;
}
</style>
