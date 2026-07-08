<template>
  <div class="page-enterprise cookie-takeover-page">
    <header class="page-head page-head--row">
      <div class="page-head__main">
        <h1>权限接管</h1>
        <p class="page-head__sub">
          先选终端。下方两种模式二选一：<strong>扩展模式</strong>需本机 Chrome
          装操作员扩展；<strong>MITM 模式</strong>仅需本机 Python + 信任证书 + 系统代理，不要操作员扩展。
        </p>
      </div>
      <div style="display: flex; gap: 8px; flex-wrap: wrap">
        <el-button type="primary" plain :loading="opZipLoading" @click="downloadOperatorExtensionZip">
          下载操作员扩展
        </el-button>
        <el-button plain :loading="mitmZipLoading" @click="downloadMitmToolkitZip">
          下载 MITM 工具包
        </el-button>
      </div>
    </header>

    <el-card class="panel">
      <el-form label-width="100px">
        <el-form-item label="终端" required>
          <div class="row picker-row">
            <el-select
              v-model="selectedAgentId"
              class="agent-picker-wide"
              filterable
              remote
              clearable
              reserve-keyword
              placeholder="搜索或选最近活跃"
              :loading="lookupLoading"
              :remote-method="runLookup"
              popper-append-to-body
              popper-class="agent-select-dropdown"
              @focus="ensureLoaded"
            >
              <el-option
                v-for="a in options"
                :key="a.agent_id"
                :label="formatAgentDropdownOneLine(a)"
                :value="a.agent_id"
              />
            </el-select>
            <el-button :icon="Refresh" circle @click="runLookup('')" :loading="lookupLoading" title="刷新列表" />
          </div>
        </el-form-item>
      </el-form>
    </el-card>

    <CookieTakeoverPanel v-if="selectedAgentId" :agent-id="selectedAgentId" />
    <el-alert v-else type="info" :closable="false" show-icon class="mt-alert">
      请先选择终端。
    </el-alert>
  </div>
</template>

<script setup lang="ts">
import { ref, onMounted, watch } from 'vue'
import { useRoute } from 'vue-router'
import { Refresh } from '@element-plus/icons-vue'
import { ElMessage } from 'element-plus'
import { HTTP_ORIGIN } from '../api/config'
import { agentApi } from '../api/agent'
import { useAgentStore } from '../store/agentStore'
import type { AgentInfo } from '../types'
import { formatAgentDropdownOneLine } from '../utils/agentSelectLabel'
import CookieTakeoverPanel from '../components/CookieTakeoverPanel.vue'

const route = useRoute()
const agentStore = useAgentStore()
const selectedAgentId = ref('')
const options = ref<AgentInfo[]>([])
const lookupLoading = ref(false)
const opZipLoading = ref(false)
const mitmZipLoading = ref(false)

async function downloadMitmToolkitZip() {
  mitmZipLoading.value = true
  try {
    const base = HTTP_ORIGIN.replace(/\/$/, '')
    const token = localStorage.getItem('webstrike_access_token')
    const r = await fetch(`${base}/api/v1/admin/operator-mitm/toolkit.zip`, {
      headers: token ? { Authorization: `Bearer ${token}` } : {},
    })
    if (!r.ok) {
      ElMessage.error(`下载失败 (${r.status})`)
      return
    }
    const blob = await r.blob()
    const url = URL.createObjectURL(blob)
    const a = document.createElement('a')
    a.href = url
    a.download = 'operator-toolkit.zip'
    a.click()
    URL.revokeObjectURL(url)
    ElMessage.success('已开始下载')
  } catch {
    ElMessage.error('下载失败')
  } finally {
    mitmZipLoading.value = false
  }
}

async function downloadOperatorExtensionZip() {
  opZipLoading.value = true
  try {
    const base = HTTP_ORIGIN.replace(/\/$/, '')
    const token = localStorage.getItem('webstrike_access_token')
    const r = await fetch(`${base}/api/v1/admin/operator-extension/zip`, {
      headers: token ? { Authorization: `Bearer ${token}` } : {},
    })
    if (!r.ok) {
      ElMessage.error(`下载失败 (${r.status})`)
      return
    }
    const blob = await r.blob()
    const url = URL.createObjectURL(blob)
    const a = document.createElement('a')
    a.href = url
    a.download = 'webstrike-operator-extension.zip'
    a.click()
    URL.revokeObjectURL(url)
    ElMessage.success('已开始下载')
  } catch {
    ElMessage.error('下载失败')
  } finally {
    opZipLoading.value = false
  }
}

async function runLookup(q: string) {
  lookupLoading.value = true
  try {
    const list = await agentApi.lookupAgents(q?.trim() || '', 100)
    options.value = list
    for (const a of list) {
      agentStore.mergeAgentIntoCache(a)
    }
  } catch {
    options.value = []
  } finally {
    lookupLoading.value = false
  }
}

function ensureLoaded() {
  if (!options.value.length && !lookupLoading.value) runLookup('')
}

onMounted(() => {
  runLookup('')
  const q = route.query.agent_id
  if (q && typeof q === 'string' && q.trim()) selectedAgentId.value = q.trim()
})

watch(
  () => route.query.agent_id,
  (q) => {
    if (q && typeof q === 'string' && q.trim()) selectedAgentId.value = q.trim()
  },
)

watch(selectedAgentId, (id) => {
  const t = (id || '').trim()
  if (t) {
    void agentStore.fetchAgentOne(t)
  }
})
</script>

<style scoped>
.page-enterprise {
  max-width: 960px;
  margin: 0 auto;
}
.page-head {
  margin-bottom: 12px;
  padding: 2px;
}
.page-head--row {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 16px;
  flex-wrap: wrap;
}
.page-head__main h1 {
  margin: 0;
  font-size: 1.35rem;
  font-weight: 700;
  color: #0f172a;
}
.page-head__sub {
  margin: 8px 0 0;
  font-size: 13px;
  line-height: 1.5;
  color: #64748b;
  max-width: 52rem;
}
.panel {
  border-radius: 12px;
  margin-bottom: 16px;
  box-shadow: 0 2px 10px rgba(15, 23, 42, 0.05);
}
.row {
  display: flex;
  align-items: center;
  gap: 8px;
  flex-wrap: wrap;
}
.picker-row {
  flex-wrap: nowrap;
}
.agent-picker-wide {
  flex: 1;
  min-width: 320px;
}
.form-hint {
  color: #64748b;
  font-size: 12px;
}
.mt-alert {
  margin-top: 16px;
}
</style>
