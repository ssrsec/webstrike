<template>
  <div class="tab-select-row">
    <el-select
      :model-value="modelValue"
      filterable
      clearable
      placeholder="可选：点右侧「刷新标签页」加载列表后选择"
      class="tab-select-el"
      :loading="loading"
      :disabled="disabled || !agentId"
      @update:model-value="$emit('update:modelValue', $event)"
    >
      <el-option
        v-for="t in tabs"
        :key="t.id"
        :label="tabLabel(t)"
        :value="String(t.id)"
      />
    </el-select>
    <el-button :disabled="disabled || !agentId || loading" @click="refresh">刷新标签页</el-button>
  </div>
</template>

<script setup lang="ts">
import { ref, watch } from 'vue'
import { ElMessage } from 'element-plus'
import { agentApi } from '../api/agent'

export interface BrowserTabRow {
  id: number
  title?: string
  url?: string
  active?: boolean
}

const props = defineProps<{
  agentId: string
  modelValue: string
  disabled?: boolean
}>()

defineEmits<{
  'update:modelValue': [v: string]
}>()

const tabs = ref<BrowserTabRow[]>([])
const loading = ref(false)

function tabLabel(t: BrowserTabRow) {
  const ti = (t.title || '无标题').replace(/\s+/g, ' ').trim().slice(0, 32)
  const u = (t.url || '').replace(/\s+/g, ' ').trim().slice(0, 48)
  const line = `#${t.id} ${ti} · ${u}`
  return line.length > 96 ? `${line.slice(0, 93)}…` : line
}

async function refresh() {
  if (!props.agentId) return
  loading.value = true
  try {
    const { task_id } = await agentApi.startBrowserTabsTask(props.agentId)
    const deadline = Date.now() + 90000
    while (Date.now() < deadline) {
      const r = await agentApi.pollBrowserTabsTask(props.agentId, task_id)
      if (!r.pending) {
        if (!r.ok) {
          const msg =
            r.error === 'timeout'
              ? '任务已标记失败（久无回传），请确认 Agent 在线后重试'
              : r.error === 'invalid_payload'
                ? '回传数据格式异常'
                : r.error || '拉取失败'
          ElMessage.warning(msg)
          tabs.value = []
          return
        }
        tabs.value = (r.tabs || []).filter((x: unknown) => {
          const o = x as { id?: unknown }
          return o && typeof o.id === 'number'
        }) as BrowserTabRow[]
        ElMessage.success(`已加载 ${tabs.value.length} 个标签页`)
        return
      }
      await new Promise((resolve) => setTimeout(resolve, 800))
    }
    ElMessage.warning('等待 Agent 回传超时，请稍后重试或确认心跳正常')
    tabs.value = []
  } catch {
    ElMessage.error('请求失败')
    tabs.value = []
  } finally {
    loading.value = false
  }
}

watch(
  () => props.agentId,
  () => {
    tabs.value = []
  },
)
</script>

<style scoped>
.tab-select-row {
  display: flex;
  align-items: center;
  gap: 8px;
  flex-wrap: nowrap;
  width: 100%;
  min-width: 0;
}
.tab-select-el {
  width: 100%;
  min-width: 0;
  max-width: 720px;
  flex: 1;
}
</style>
