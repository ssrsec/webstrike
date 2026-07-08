<template>
  <div class="page-enterprise task-dispatch-page">
    <header class="page-head">
      <div class="page-head__main">
        <h1>任务下发</h1>
      </div>
    </header>

    <el-card class="panel panel--agent">
      <el-form label-width="88px">
        <el-form-item label="终端" required>
          <div class="row picker-row">
            <el-select
              v-model="agentId"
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

    <TaskSubmitPanel :agent-id="agentId" />
  </div>
</template>

<script setup lang="ts">
import { ref, onMounted, watch } from 'vue'
import { useRoute } from 'vue-router'
import { Refresh } from '@element-plus/icons-vue'
import { agentApi } from '../api/agent'
import type { AgentInfo } from '../types'
import { formatAgentDropdownOneLine } from '../utils/agentSelectLabel'
import TaskSubmitPanel from '../components/TaskSubmitPanel.vue'

const route = useRoute()
const agentId = ref('')
const options = ref<AgentInfo[]>([])
const lookupLoading = ref(false)

async function runLookup(q: string) {
  lookupLoading.value = true
  try {
    options.value = await agentApi.lookupAgents(q?.trim() || '', 100)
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
  if (q && typeof q === 'string' && q.trim()) agentId.value = q.trim()
})

watch(
  () => route.query.agent_id,
  (q) => {
    if (q && typeof q === 'string' && q.trim()) agentId.value = q.trim()
  },
)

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
.page-head__main h1 {
  margin: 0;
  font-size: 1.35rem;
  font-weight: 700;
  color: #0f172a;
}
.panel {
  border-radius: 12px;
  margin-bottom: 14px;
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
</style>
