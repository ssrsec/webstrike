<template>
  <div class="dash-page">
    <header class="dash-hero">
      <div class="hero-text">
        <h1>仪表盘</h1>
      </div>
      <div class="hero-actions">
        <span class="update-pill">
          <el-icon><Clock /></el-icon>
          {{ lastUpdateTime }}
        </span>
        <el-button type="primary" :icon="Refresh" :loading="loading" @click="refresh">
          刷新数据
        </el-button>
      </div>
    </header>

    <!-- 核心指标卡片 -->
    <el-row :gutter="16" class="stat-row">
      <el-col :xs="24" :sm="12" :lg="6">
        <div class="stat-card stat-card--agents">
          <div class="stat-card__icon">
            <el-icon><Monitor /></el-icon>
          </div>
          <div class="stat-card__body">
            <span class="stat-card__label">Agent 总数</span>
            <strong class="stat-card__value">{{ displayTotalAgents }}</strong>
            <div class="stat-card__sub">
              <span class="dot dot--ok" />在线 {{ displayOnline }}
              <span class="dot dot--off" />离线 {{ displayOffline }}
            </div>
          </div>
        </div>
      </el-col>
      <el-col :xs="24" :sm="12" :lg="6">
        <div class="stat-card stat-card--tasks">
          <div class="stat-card__icon">
            <el-icon><List /></el-icon>
          </div>
          <div class="stat-card__body">
            <span class="stat-card__label">任务总数</span>
            <strong class="stat-card__value">{{ displayTasksTotal }}</strong>
            <span class="stat-card__hint">历史累计下发</span>
          </div>
        </div>
      </el-col>
      <el-col :xs="24" :sm="12" :lg="6">
        <div class="stat-card stat-card--vault">
          <div class="stat-card__icon">
            <el-icon><FolderOpened /></el-icon>
          </div>
          <div class="stat-card__body">
            <span class="stat-card__label">Vault 回传</span>
            <strong class="stat-card__value">{{ displayVault }}</strong>
            <span class="stat-card__hint">数据条目</span>
          </div>
        </div>
      </el-col>
      <el-col :xs="24" :sm="12" :lg="6">
        <div class="stat-card stat-card--proxy">
          <div class="stat-card__icon">
            <el-icon><Share /></el-icon>
          </div>
          <div class="stat-card__body">
            <span class="stat-card__label">网关隧道会话</span>
            <strong class="stat-card__value">{{ displayVault }}</strong>
            <span class="stat-card__hint">经 Agent 网络访问建议从「权限接管」进入</span>
          </div>
        </div>
      </el-col>
    </el-row>

    <!-- 可视化统计 -->
    <el-row :gutter="16" class="charts-row">
      <el-col :xs="24" :lg="10">
        <div class="panel panel--chart">
          <div class="panel__head">
            <h3>Agent 在线占比</h3>
            <span class="panel__muted">共 {{ displayTotalAgents }} 台</span>
          </div>
          <div class="donut-wrap">
            <div
              class="donut"
              :style="{
                background: donutGradient,
              }"
            >
              <div class="donut__hole">
                <span class="donut__pct">{{ agentOnlinePct }}%</span>
                <span class="donut__lbl">在线率</span>
              </div>
            </div>
            <ul class="donut-legend">
              <li>
                <i class="lg lg--on" />在线 <b>{{ displayOnline }}</b>
              </li>
              <li>
                <i class="lg lg--off" />离线 <b>{{ displayOffline }}</b>
              </li>
            </ul>
          </div>
        </div>
      </el-col>
      <el-col :xs="24" :lg="14">
        <div class="panel panel--bars">
          <div class="panel__head">
            <h3>任务状态分布</h3>
            <span class="panel__muted">按状态计数</span>
          </div>
          <div v-if="taskStatusEntries.length" class="bar-list">
            <div v-for="row in taskStatusEntries" :key="row.key" class="bar-item">
              <div class="bar-item__label">
                <el-tag size="small" :type="taskTagType(row.key)" effect="light">{{ row.label }}</el-tag>
                <span class="bar-item__n">{{ row.n }}</span>
              </div>
              <div class="bar-track">
                <div
                  class="bar-fill"
                  :class="'bar-fill--' + row.tone"
                  :style="{ width: row.pct + '%' }"
                />
              </div>
            </div>
          </div>
          <el-empty v-else description="暂无任务数据" :image-size="72" />
        </div>
      </el-col>
    </el-row>

    <!-- 快捷入口 -->
    <div class="quick-links">
      <span class="quick-links__title">快捷入口</span>
      <el-button @click="$router.push('/agents')">
        <el-icon><List /></el-icon>
        Agent 列表
      </el-button>
      <el-button @click="$router.push('/control/realtime')">
        <el-icon><Monitor /></el-icon>
        实时控制
      </el-button>
      <el-button @click="$router.push('/control/task-dispatch')">
        <el-icon><EditPen /></el-icon>
        任务下发
      </el-button>
      <el-button @click="$router.push('/agent-data')">
        <el-icon><FolderOpened /></el-icon>
        任务结果
      </el-button>
      <el-button @click="$router.push('/generator')">
        <el-icon><Download /></el-icon>
        生成 Agent
      </el-button>
    </div>
  </div>
</template>

<script setup lang="ts">
import { ref, computed, onMounted } from 'vue'
import {
  Refresh,
  Monitor,
  List,
  EditPen,
  FolderOpened,
  Share,
  Clock,
  Download,
} from '@element-plus/icons-vue'
import { ElMessage } from 'element-plus'
import { proxyApi, type StatsSummary } from '../api/proxy'

const statsSummary = ref<StatsSummary | null>(null)
const loading = ref(false)
const lastUpdate = ref(0)

const displayTotalAgents = computed(() => statsSummary.value?.agents_total ?? 0)
const displayOnline = computed(() => statsSummary.value?.agents_online ?? 0)
const displayOffline = computed(() =>
  Math.max(0, displayTotalAgents.value - displayOnline.value),
)
const displayTasksTotal = computed(() => statsSummary.value?.tasks_total ?? 0)
const displayVault = computed(() => statsSummary.value?.vault_entries ?? 0)

const agentOnlinePct = computed(() => {
  const t = displayTotalAgents.value
  if (!t) return 0
  return Math.min(100, Math.round((displayOnline.value / t) * 100))
})

const donutGradient = computed(() => {
  const p = agentOnlinePct.value
  return `conic-gradient(
    var(--dash-online) 0% ${p}%,
    var(--dash-offline) ${p}% 100%
  )`
})

const TASK_LABELS: Record<string, string> = {
  pending: '待处理',
  processing: '执行中',
  completed: '已完成',
  failed: '失败',
}

const taskStatusEntries = computed(() => {
  const raw = statsSummary.value?.tasks_by_status || {}
  const max = Math.max(1, ...Object.values(raw).map((n) => Number(n) || 0))
  return Object.entries(raw).map(([key, n]) => {
    const num = Number(n) || 0
    let tone = 'neutral'
    if (key === 'completed') tone = 'ok'
    else if (key === 'failed') tone = 'bad'
    else if (key === 'processing') tone = 'warn'
    return {
      key,
      label: TASK_LABELS[key] || key,
      n: num,
      pct: Math.round((num / max) * 100),
      tone,
    }
  })
})

function taskTagType(key: string): 'success' | 'warning' | 'info' | 'danger' {
  if (key === 'completed') return 'success'
  if (key === 'failed') return 'danger'
  if (key === 'processing') return 'warning'
  return 'info'
}

const lastUpdateTime = computed(() => {
  if (!lastUpdate.value) return '尚未拉取'
  return new Date(lastUpdate.value).toLocaleString('zh-CN')
})

const refresh = async () => {
  loading.value = true
  try {
    statsSummary.value = await proxyApi.statsSummary()
    lastUpdate.value = Date.now()
    ElMessage.success('数据已更新')
  } catch {
    statsSummary.value = null
    ElMessage.error('统计接口失败')
  } finally {
    loading.value = false
  }
}

onMounted(() => {
  refresh()
})
</script>

<style scoped>
.dash-page {
  --dash-online: #10b981;
  --dash-offline: #e2e8f0;
  --dash-card-shadow: 0 2px 10px rgba(15, 23, 42, 0.05);
  max-width: 1280px;
  margin: 0 auto;
}

.dash-hero {
  display: flex;
  flex-wrap: wrap;
  align-items: flex-end;
  justify-content: space-between;
  gap: 12px;
  margin-bottom: 16px;
  padding: 2px 2px 4px;
}

.hero-text h1 {
  margin: 0;
  font-size: 1.4rem;
  font-weight: 700;
  color: #0f172a;
  letter-spacing: -0.02em;
}

.hero-text p {
  margin: 6px 0 0;
  font-size: 0.9rem;
  color: #64748b;
}

.hero-actions {
  display: flex;
  align-items: center;
  gap: 12px;
}

.update-pill {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  padding: 8px 14px;
  border-radius: 999px;
  background: #fff;
  border: 1px solid #e2e8f0;
  font-size: 12px;
  color: #64748b;
  box-shadow: var(--dash-card-shadow);
}

.stat-row {
  margin-bottom: 8px;
}

.stat-card {
  display: flex;
  gap: 16px;
  padding: 16px 16px;
  border-radius: 12px;
  background: #fff;
  border: 1px solid #eef2f7;
  box-shadow: var(--dash-card-shadow);
  margin-bottom: 16px;
}

.stat-card__icon {
  width: 52px;
  height: 52px;
  border-radius: 14px;
  display: flex;
  align-items: center;
  justify-content: center;
  font-size: 24px;
  color: #fff;
  flex-shrink: 0;
}

.stat-card--agents .stat-card__icon {
  background: linear-gradient(135deg, #0ea5e9, #6366f1);
}
.stat-card--tasks .stat-card__icon {
  background: linear-gradient(135deg, #8b5cf6, #a855f7);
}
.stat-card--vault .stat-card__icon {
  background: linear-gradient(135deg, #f59e0b, #ea580c);
}
.stat-card--proxy .stat-card__icon {
  background: linear-gradient(135deg, #14b8a6, #059669);
}

.stat-card__body {
  min-width: 0;
  flex: 1;
}

.stat-card__label {
  display: block;
  font-size: 13px;
  color: #64748b;
  margin-bottom: 4px;
}

.stat-card__value {
  display: block;
  font-size: 1.75rem;
  font-weight: 700;
  color: #0f172a;
  line-height: 1.2;
  letter-spacing: -0.02em;
}

.stat-card__hint {
  display: block;
  margin-top: 4px;
  font-size: 12px;
  color: #94a3b8;
}

.stat-card__sub {
  margin-top: 8px;
  font-size: 12px;
  color: #64748b;
  display: flex;
  align-items: center;
  gap: 12px;
  flex-wrap: wrap;
}

.dot {
  display: inline-block;
  width: 6px;
  height: 6px;
  border-radius: 50%;
  margin-right: 4px;
  vertical-align: middle;
}
.dot--ok {
  background: var(--dash-online);
}
.dot--off {
  background: #94a3b8;
}

.charts-row {
  margin-top: 8px;
}

.panel {
  background: #fff;
  border: 1px solid #eef2f7;
  border-radius: 12px;
  padding: 16px 18px;
  box-shadow: var(--dash-card-shadow);
  margin-bottom: 16px;
  min-height: 280px;
}

.panel__head {
  display: flex;
  align-items: baseline;
  justify-content: space-between;
  margin-bottom: 20px;
}

.panel__head h3 {
  margin: 0;
  font-size: 1rem;
  font-weight: 600;
  color: #0f172a;
}

.panel__muted {
  font-size: 12px;
  color: #94a3b8;
}

.donut-wrap {
  display: flex;
  align-items: center;
  justify-content: center;
  gap: 32px;
  flex-wrap: wrap;
  padding: 8px 0;
}

.donut {
  width: 160px;
  height: 160px;
  border-radius: 50%;
  position: relative;
  flex-shrink: 0;
}

.donut__hole {
  position: absolute;
  inset: 28px;
  border-radius: 50%;
  background: #fff;
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  box-shadow: inset 0 0 0 1px #f1f5f9;
}

.donut__pct {
  font-size: 1.5rem;
  font-weight: 800;
  color: #0f172a;
  line-height: 1;
}

.donut__lbl {
  font-size: 11px;
  color: #94a3b8;
  margin-top: 4px;
}

.donut-legend {
  list-style: none;
  margin: 0;
  padding: 0;
  font-size: 14px;
  color: #475569;
}

.donut-legend li {
  display: flex;
  align-items: center;
  gap: 8px;
  margin-bottom: 10px;
}

.donut-legend b {
  color: #0f172a;
  font-weight: 600;
}

.lg {
  width: 10px;
  height: 10px;
  border-radius: 50%;
  display: inline-block;
}
.lg--on {
  background: var(--dash-online);
}
.lg--off {
  background: #cbd5e1;
}

.bar-list {
  display: flex;
  flex-direction: column;
  gap: 16px;
}

.bar-item__label {
  display: flex;
  align-items: center;
  justify-content: space-between;
  margin-bottom: 6px;
}

.bar-item__n {
  font-weight: 600;
  color: #0f172a;
  font-size: 14px;
}

.bar-track {
  height: 10px;
  border-radius: 999px;
  background: #f1f5f9;
  overflow: hidden;
}

.bar-fill {
  height: 100%;
  border-radius: 999px;
  transition: width 0.5s ease;
}

.bar-fill--ok {
  background: linear-gradient(90deg, #10b981, #34d399);
}
.bar-fill--bad {
  background: linear-gradient(90deg, #ef4444, #f87171);
}
.bar-fill--warn {
  background: linear-gradient(90deg, #f59e0b, #fbbf24);
}
.bar-fill--neutral {
  background: linear-gradient(90deg, #64748b, #94a3b8);
}

.quick-links {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 10px;
  padding: 14px 16px;
  background: #fff;
  border: 1px solid #e2e8f0;
  border-radius: 12px;
  margin-top: 8px;
  box-shadow: var(--dash-card-shadow);
}

.quick-links__title {
  font-size: 13px;
  font-weight: 600;
  color: #64748b;
  margin-right: 8px;
}

.quick-links .el-button {
  border-radius: 10px;
}
</style>
