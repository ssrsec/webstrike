<template>
  <div class="http-console-panel">
    <el-form :model="form" label-width="120px" class="console-form">
      <el-form-item label="URL" required>
        <el-input v-model="form.url" placeholder="https://..." />
      </el-form-item>
      <el-form-item label="方法">
        <el-select v-model="form.method" style="width: 160px">
          <el-option label="GET" value="GET" />
          <el-option label="POST" value="POST" />
          <el-option label="PUT" value="PUT" />
          <el-option label="DELETE" value="DELETE" />
          <el-option label="PATCH" value="PATCH" />
        </el-select>
      </el-form-item>
      <el-form-item label="Headers (JSON)">
        <el-input v-model="form.headersText" type="textarea" :rows="3" placeholder="{}" />
      </el-form-item>
      <el-form-item label="Body">
        <el-input v-model="form.body" type="textarea" :rows="5" />
      </el-form-item>
      <el-form-item label="标签页">
        <AgentBrowserTabSelect v-model="form.tab_id" :agent-id="effectiveAgentId" class="tab-select-inline" />
      </el-form-item>
      <el-form-item>
        <template #label>
          <span>Tab 上下文</span>
          <el-tooltip
            placement="top"
            max-width="320"
            content="开启：在扩展选中的具体标签页里注入脚本发起 fetch/XHR，请求会携带该站点 Cookie（同站策略仍适用）。关闭：由扩展后台（Service Worker）发请求，一般不带目标站登录 Cookie。"
          >
            <el-icon class="label-help"><QuestionFilled /></el-icon>
          </el-tooltip>
        </template>
        <el-switch v-model="form.in_tab_context" />
      </el-form-item>
      <el-form-item>
        <el-button type="primary" :loading="submitting" :disabled="!effectiveAgentId" @click="submit">
          下发请求
        </el-button>
      </el-form-item>
    </el-form>

    <div class="history-head">
      <span class="history-title">最近下发</span>
    </div>
    <el-table :data="history" size="small" class="enterprise-table" stripe empty-text="暂无记录">
      <el-table-column prop="time" label="时间" width="180" />
      <el-table-column prop="task_id" label="任务 ID" min-width="200" show-overflow-tooltip />
      <el-table-column prop="message" label="结果" min-width="120" />
    </el-table>
  </div>
</template>

<script setup lang="ts">
import { ref, watch, computed } from 'vue'
import { QuestionFilled } from '@element-plus/icons-vue'
import AgentBrowserTabSelect from './AgentBrowserTabSelect.vue'
import { agentApi } from '../api/agent'
import { ElMessage } from 'element-plus'

const props = defineProps<{ agentId: string }>()
const effectiveAgentId = computed(() => (props.agentId || '').trim())

const form = ref({
  url: 'https://httpbin.org/get',
  method: 'GET',
  headersText: '{}',
  body: '',
  tab_id: '',
  in_tab_context: true,
})

const submitting = ref(false)
const history = ref<{ time: string; task_id: string; message: string }[]>([])

watch(
  () => props.agentId,
  () => {
    form.value.tab_id = ''
  },
)

async function submit() {
  const aid = effectiveAgentId.value
  if (!aid || !form.value.url) {
    ElMessage.warning('请先选择终端并填写 URL')
    return
  }
  let headers: Record<string, string> = {}
  try {
    headers = JSON.parse(form.value.headersText || '{}')
  } catch {
    ElMessage.error('Headers 不是合法 JSON')
    return
  }
  submitting.value = true
  try {
    const payload: Record<string, unknown> = {
      url: form.value.url,
      method: form.value.method,
      headers,
      body: form.value.body || undefined,
      in_tab_context: form.value.in_tab_context,
    }
    if (form.value.tab_id) {
      const n = parseInt(String(form.value.tab_id), 10)
      if (!Number.isNaN(n)) payload.tab_id = n
    }

    const r = await agentApi.createTask({
      agent_id: aid,
      action: 'http_request',
      payload,
    })
    history.value.unshift({
      time: new Date().toLocaleString('zh-CN'),
      task_id: r.task_id,
      message: r.message || (r.success ? '已创建' : '失败'),
    })
    ElMessage.success('任务已创建，请在任务结果中查看')
  } finally {
    submitting.value = false
  }
}
</script>

<style scoped>
.http-console-panel {
  max-width: 760px;
}
.console-form {
  padding: 4px 0 12px;
}
.history-head {
  padding: 10px 0 8px;
  border-top: 1px solid var(--el-border-color-lighter);
  margin-top: 8px;
}
.history-title {
  font-weight: 600;
  color: var(--el-text-color-primary);
}
.enterprise-table {
  width: 100%;
}
.label-help {
  margin-left: 4px;
  vertical-align: middle;
  cursor: help;
  color: var(--el-text-color-secondary);
}
.tab-select-inline {
  width: 100%;
  min-width: 0;
  max-width: 720px;
}
</style>
