<template>
  <div class="agent-detail">
    <el-card>
      <template #header>
        <div class="card-header">
          <span>
            终端详情
            <template v-if="agent?.seq != null"> #{{ agent.seq }}</template>
          </span>
          <el-button
            type="primary"
            :icon="Refresh"
            @click="refresh"
            :loading="loading"
          >
            刷新
          </el-button>
        </div>
      </template>
      
      <div v-if="agent" class="agent-info">
        <el-descriptions :column="3" border class="detail-desc">
          <el-descriptions-item label="备注" :span="2">{{ agent.remark?.trim() || '—' }}</el-descriptions-item>
          <el-descriptions-item label="状态">
            <el-tag :type="agent.is_online ? 'success' : 'info'">
              {{ agent.is_online ? '在线' : '离线' }}
            </el-tag>
          </el-descriptions-item>

          <el-descriptions-item label="出口 IP">{{ agent.public_ip?.trim() || '—' }}</el-descriptions-item>
          <el-descriptions-item label="连入 C2 IP">{{ agent.ip?.trim() || '—' }}</el-descriptions-item>
          <el-descriptions-item label="地理位置（IP）">
            <GeoDisplayCell :agent="agent" />
          </el-descriptions-item>

          <el-descriptions-item label="操作系统">{{ agent.os }}</el-descriptions-item>
          <el-descriptions-item label="浏览器">{{ agent.browser || '—' }}</el-descriptions-item>
          <el-descriptions-item label="扩展名称" :span="3">
            <el-tooltip
              :disabled="extNameLine.length === 0 || extNameLine.length <= 72"
              :content="extNameLine"
              placement="top"
              :show-after="300"
            >
              <span class="ext-name-detail">{{ extNameLine || '—' }}</span>
            </el-tooltip>
          </el-descriptions-item>
          <el-descriptions-item label="平台">{{ agent.platform || '—' }}</el-descriptions-item>
          <el-descriptions-item label="语言">{{ agent.language || '—' }}</el-descriptions-item>
          <el-descriptions-item label="屏幕分辨率">
            {{ agent.screen_resolution || '—' }}
          </el-descriptions-item>
          <el-descriptions-item label="时区（UTC 偏移）">
            {{ timezoneLine(agent) }}
          </el-descriptions-item>
          <el-descriptions-item label="User Agent" :span="3">
            {{ agent.user_agent }}
          </el-descriptions-item>

          <el-descriptions-item label="心跳（抖动）">
            <span>{{ jitterLine(agent) }}</span>
            <el-button type="primary" link class="beacon-set-btn" @click="beaconDialogVisible = true">设置</el-button>
          </el-descriptions-item>
          <el-descriptions-item label="初始上线时间">
            {{ formatTime(agent.created_at || agent.last_seen) }}
          </el-descriptions-item>
          <el-descriptions-item label="最后活跃时间">
            {{ formatTime(agent.last_seen) }}
          </el-descriptions-item>
        </el-descriptions>

        <div class="detail-actions">
          <el-button type="warning" @click="handleClearData" :loading="clearingData">清除数据</el-button>
          <el-button type="danger" @click="handleDelete" :loading="deleting">拉黑终端</el-button>
          <el-button :disabled="!agent?.is_online" :loading="remoteStopLoading" @click="sendRemoteStop">
            远程停用扩展
          </el-button>
          <el-button
            type="warning"
            :disabled="!agent?.is_online"
            :loading="remoteUninstallLoading"
            @click="sendRemoteUninstall"
          >
            远程卸载扩展
          </el-button>
        </div>
      </div>
    </el-card>

    <el-card v-if="agent" style="margin-top: 20px" class="quick-card">
      <template #header>
        <span>快捷入口</span>
      </template>
      <el-space wrap class="quick-space">
        <el-button type="primary" plain @click="goCookieTakeover">权限接管</el-button>
        <el-button @click="goTaskDispatch">任务下发</el-button>
        <el-button @click="goAgentData">任务结果</el-button>
        <el-button @click="goRealtime">实时控制</el-button>
      </el-space>
    </el-card>

    <el-dialog
      v-model="beaconDialogVisible"
      title="Beacon（间隔 / 抖动 %）"
      width="480px"
      destroy-on-close
      @closed="beaconDialogVisible = false"
    >
      <p v-if="agent" class="form-hint" style="margin: 0 0 14px">
        与 Cobalt Strike 的 sleep / jitter% 类似；保存后由<strong>下一次心跳响应</strong>下发。当前：
        <strong>{{ jitterLine(agent) }}</strong>
      </p>
      <el-form label-width="72px" @submit.prevent="saveBeacon">
        <el-form-item label="间隔">
          <el-input-number v-model="beaconValue" :min="1" :max="10080" :step="1" style="width: 130px" />
          <el-select v-model="beaconUnit" style="width: 88px; margin-left: 8px">
            <el-option label="秒 (s)" value="s" />
            <el-option label="分 (m)" value="m" />
            <el-option label="时 (h)" value="h" />
            <el-option label="天 (d)" value="d" />
          </el-select>
        </el-form-item>
        <el-form-item label="抖动">
          <el-input-number v-model="beaconJitterPct" :min="0" :max="99" style="width: 110px" />
          <span class="form-hint-inline">%</span>
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="beaconDialogVisible = false">取消</el-button>
        <el-button type="primary" :loading="beaconSaving" @click="saveBeacon">保存</el-button>
      </template>
    </el-dialog>
  </div>
</template>

<script setup lang="ts">
import { ref, computed, onMounted, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { Refresh } from '@element-plus/icons-vue'
import { useAgentStore } from '../store/agentStore'
import { useTaskStore } from '../store/taskStore'
import { agentApi } from '../api/agent'
import type { AgentInfo } from '../types'
import { ElMessage, ElMessageBox } from 'element-plus'
import {
  formatAgentTimezoneLine,
  formatHeartbeatJitter,
  msToBeaconValueAndUnit,
  beaconValueUnitToMs,
} from '../utils/timezoneDisplay'
import GeoDisplayCell from '../components/GeoDisplayCell.vue'

const route = useRoute()
const router = useRouter()
const agentId = computed(() => route.params.agentId as string)

const agentStore = useAgentStore()
const taskStore = useTaskStore()

const loading = computed(() => agentStore.loading)
const clearingData = ref(false)
const deleting = ref(false)

const agent = computed(() => agentStore.getAgentById(agentId.value))

const extNameLine = computed(() => (agent.value?.extension_name || '').trim())

const beaconDialogVisible = ref(false)
const beaconValue = ref(5)
const beaconUnit = ref<'s' | 'm' | 'h' | 'd'>('s')
const beaconJitterPct = ref(0)
const beaconSaving = ref(false)

watch(
  () => agent.value,
  (a) => {
    if (!a) return
    const base = a.hb_base_ms ?? 5000
    const jit = a.hb_jitter_ms ?? 0
    const { value, unit } = msToBeaconValueAndUnit(base)
    beaconValue.value = value
    beaconUnit.value = unit
    beaconJitterPct.value = base > 0 ? Math.min(99, Math.max(0, Math.round((jit / base) * 100))) : 0
  },
  { immediate: true },
)

async function saveBeacon() {
  const id = agent.value?.agent_id
  if (!id) return
  const ms = beaconValueUnitToMs(beaconValue.value, beaconUnit.value)
  if (ms < 3000 || ms > 604800000) {
    ElMessage.warning('间隔需在 3 秒～7 天之间')
    return
  }
  beaconSaving.value = true
  try {
    const updated = await agentApi.patchAgentBeacon(id, {
      hb_base_ms: ms,
      hb_jitter_pct: beaconJitterPct.value,
    })
    agentStore.mergeAgentIntoCache(updated)
    ElMessage.success('已保存，终端下次心跳后生效')
    beaconDialogVisible.value = false
  } catch {
    /* axios 拦截器 */
  } finally {
    beaconSaving.value = false
  }
}

function goAgentData() {
  const id = agent.value?.agent_id
  if (!id) return
  router.push({ path: '/agent-data', query: { agent_id: id } })
}

function goRealtime() {
  const id = agent.value?.agent_id
  if (!id) return
  router.push({ path: '/control/realtime', query: { agent_id: id } })
}

function goCookieTakeover() {
  const id = agent.value?.agent_id
  if (!id) return
  router.push({ path: '/control/cookie-takeover', query: { agent_id: id } })
}

function goTaskDispatch() {
  const id = agent.value?.agent_id
  if (!id) return
  router.push({ path: '/control/task-dispatch', query: { agent_id: id } })
}

function timezoneLine(a: AgentInfo) {
  return formatAgentTimezoneLine(a.timezone_offset_minutes, a.timezone)
}

function jitterLine(a: AgentInfo) {
  return formatHeartbeatJitter(a.hb_base_ms, a.hb_jitter_ms)
}

const remoteStopLoading = ref(false)
const remoteUninstallLoading = ref(false)

async function sendRemoteStop() {
  if (!agentId.value) return
  try {
    await ElMessageBox.confirm(
      '确定向该终端下发「远程停用扩展」吗？扩展将停止上报与执行任务（需 manifest 含 management 等权限）。',
      '确认远程停用',
      {
        confirmButtonText: '确定下发',
        cancelButtonText: '取消',
        type: 'warning',
      },
    )
  } catch {
    return
  }
  remoteStopLoading.value = true
  try {
    const ok = await taskStore.createTask(agentId.value, 'self_stop', {})
    ElMessage[ok ? 'success' : 'error'](ok ? '已下发远程停用' : '下发失败')
  } finally {
    remoteStopLoading.value = false
  }
}

async function sendRemoteUninstall() {
  if (!agentId.value) return
  try {
    await ElMessageBox.confirm(
      '确定向该终端下发「远程卸载扩展」吗？将尝试从浏览器移除本扩展（效果依赖 Chrome 策略与权限，可能需用户交互）。',
      '确认远程卸载',
      {
        confirmButtonText: '确定下发',
        cancelButtonText: '取消',
        type: 'warning',
      },
    )
  } catch {
    return
  }
  remoteUninstallLoading.value = true
  try {
    const ok = await taskStore.createTask(agentId.value, 'self_uninstall', {})
    ElMessage[ok ? 'success' : 'error'](ok ? '已下发远程卸载' : '下发失败')
  } finally {
    remoteUninstallLoading.value = false
  }
}

watch(agentId, () => {
  if (agentId.value) {
    void agentStore.fetchAgentOne(agentId.value)
  }
})

const formatTime = (timestamp: number) => {
  return new Date(timestamp * 1000).toLocaleString('zh-CN')
}

const refresh = async () => {
  await agentStore.fetchAgentOne(agentId.value)
  ElMessage.success('刷新成功')
}

const handleClearData = async () => {
  try {
    await ElMessageBox.confirm(
      '确定要清除此 Agent 的所有数据吗？这将删除所有任务和 Vault 数据，但保留 Agent 记录。',
      '确认清除',
      {
        confirmButtonText: '确定',
        cancelButtonText: '取消',
        type: 'warning',
      }
    )
    
    clearingData.value = true
    const result = await agentApi.clearAgentData(agentId.value)
    ElMessage.success(`数据已清除（任务: ${result.deleted_tasks}, Vault: ${result.deleted_vaults}）`)
    await refresh()
  } catch (error: any) {
    if (error !== 'cancel') {
      ElMessage.error('清除数据失败: ' + (error.message || '未知错误'))
    }
  } finally {
    clearingData.value = false
  }
}

const handleDelete = async () => {
  try {
    await ElMessageBox.confirm(
      '确定拉黑此终端吗？将从列表移除并写入黑名单，扩展停止上报（不会自动从浏览器卸载）；可在「黑名单」中解除。',
      '确认拉黑',
      {
        confirmButtonText: '确定',
        cancelButtonText: '取消',
        type: 'warning',
      }
    )
    
    deleting.value = true
    await agentApi.deleteAgent(agentId.value)
    ElMessage.success('已拉黑')
    router.push('/agents')
  } catch (error: any) {
    if (error !== 'cancel') {
      ElMessage.error('拉黑失败: ' + (error.message || '未知错误'))
    }
  } finally {
    deleting.value = false
  }
}

onMounted(() => {
  void refresh()
})
</script>

<style scoped>
.agent-detail {
  max-width: 1400px;
  margin: 0 auto;
}

.card-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
  flex-wrap: wrap;
  gap: 8px;
}

.vault-toolbar {
  display: flex;
  align-items: center;
  flex-wrap: wrap;
  gap: 8px;
}

.agent-info {
  margin-bottom: 20px;
}

.detail-desc :deep(.el-descriptions__label) {
  white-space: nowrap;
}

.detail-actions {
  display: flex;
  flex-wrap: wrap;
  gap: 10px;
  align-items: center;
  margin-top: 20px;
  padding-top: 4px;
}

.mono-id {
  font-family: ui-monospace, SFMono-Regular, Menlo, Monaco, Consolas, monospace;
  font-size: 12px;
  word-break: break-all;
  color: #64748b;
  margin-right: 8px;
}

.vault-data {
  background: #f5f5f5;
  padding: 10px;
  border-radius: 4px;
  max-height: 300px;
  overflow: auto;
  font-size: 12px;
}

.form-hint {
  margin-left: 8px;
  color: #909399;
  font-size: 12px;
}

.takeover-hint {
  font-size: 13px;
  color: #606266;
  margin: 0 0 8px;
}

.takeover-url-row {
  display: flex;
  align-items: center;
  flex-wrap: wrap;
  gap: 8px;
}

.vault-preview {
  margin-bottom: 8px;
}

.beacon-set-btn {
  margin-left: 10px;
  vertical-align: baseline;
}

.quick-space {
  padding-top: 4px;
}

.ext-name-detail {
  display: inline-block;
  max-width: 100%;
  line-height: 1.5;
  word-break: break-word;
  white-space: normal;
  vertical-align: top;
}
</style>
