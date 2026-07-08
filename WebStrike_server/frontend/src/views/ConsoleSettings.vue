<template>
  <div class="page-enterprise settings-page">
    <header class="page-head">
      <div class="page-head__main">
        <h1>系统设置</h1>
      </div>
    </header>

    <el-row :gutter="24" class="settings-grid">
      <el-col :xs="24" :lg="12">
        <el-card shadow="never" class="settings-card settings-card--site">
          <template #header>
            <span class="settings-card__title">登录入口与根路径</span>
          </template>
          <el-form
            class="settings-form settings-form--site"
            label-width="168px"
            label-position="right"
            v-loading="loading"
          >
            <el-form-item label="隐藏登录入口">
              <div class="field-stack">
                <div class="switch-row">
                  <el-switch v-model="form.login_path_hidden" />
                </div>
              </div>
            </el-form-item>
            <el-form-item label="登录路径">
              <div class="field-stack">
                <el-input v-model="form.login_path" placeholder="/login" class="input-constrained" clearable />
              </div>
            </el-form-item>
            <el-form-item label="根路径伪装模板">
              <div class="field-stack">
                <el-select
                  v-model="form.decoy_template"
                  class="input-constrained"
                  placeholder="选择模板"
                  filterable
                >
                  <el-option label="内置 Nginx 欢迎页" value="nginx" />
                  <el-option
                    v-for="t in decoySelectOptions"
                    :key="t.id"
                    :label="`${t.name}（${t.id.slice(0, 8)}…）`"
                    :value="t.id"
                  />
                </el-select>
                <div class="form-hint" style="margin-top: 6px">
                  自定义模板在右侧管理；须为单个 HTML 文档（仅文本，最大约 512KB）。被引用的模板可编辑，删除前请先在左侧更换选项。
                </div>
              </div>
            </el-form-item>
            <el-form-item label="未登录访问 / 时重定向">
              <div class="field-stack">
                <el-input
                  v-model="redirectInput"
                  placeholder="https://…（可选）"
                  class="input-constrained input-constrained--wide"
                  clearable
                />
              </div>
            </el-form-item>
            <el-form-item class="settings-form__actions" label-width="0">
              <el-button type="primary" :loading="saving" @click="saveSite">保存站点策略</el-button>
            </el-form-item>
          </el-form>
        </el-card>
      </el-col>
      <el-col :xs="24" :lg="12">
        <el-card shadow="never" class="settings-card settings-card--decoy">
          <template #header>
            <span class="settings-card__title">根路径伪装 — 自定义 HTML</span>
          </template>
          <div class="decoy-tpl-toolbar">
            <el-button type="primary" size="small" @click="openDecoyDialog()">新建</el-button>
            <el-button size="small" :loading="decoyListLoading" @click="refreshDecoyAll">刷新</el-button>
          </div>
          <div v-loading="decoyListLoading" class="decoy-card-grid-wrap">
            <el-empty v-if="!decoyListLoading && decoyTemplatesPage.length === 0" description="暂无自定义模板" />
            <el-row v-else :gutter="10" class="decoy-card-grid">
              <el-col v-for="row in decoyTemplatesPage" :key="row.id" :xs="24" :sm="24" :md="12">
                <el-card shadow="hover" class="decoy-mini-card">
                  <div class="decoy-mini-card__head">
                    <span class="decoy-mini-card__title">{{ row.name }}</span>
                    <el-tag v-if="isDecoyInUse(row)" type="success" size="small" effect="plain">使用中</el-tag>
                  </div>
                  <div class="decoy-mini-card__meta">
                    <code class="decoy-mini-card__id">{{ row.id }}</code>
                    <span class="decoy-mini-card__time">{{ formatDecoyTime(row.updated_at) }}</span>
                  </div>
                  <div class="decoy-mini-card__actions">
                    <el-button link type="primary" size="small" @click="openDecoyDialog(row)">编辑</el-button>
                    <el-tooltip
                      :disabled="!isDecoyInUse(row)"
                      placement="top"
                      content="当前站点正在使用该模板，请先在左侧「根路径伪装模板」更换后再删除"
                    >
                      <span class="decoy-del-wrap">
                        <el-button
                          link
                          type="danger"
                          size="small"
                          :disabled="isDecoyInUse(row)"
                          @click="onDeleteDecoy(row)"
                        >
                          删除
                        </el-button>
                      </span>
                    </el-tooltip>
                  </div>
                </el-card>
              </el-col>
            </el-row>
          </div>
          <el-pagination
            v-if="decoyTotal > 0"
            v-model:current-page="decoyPage"
            v-model:page-size="decoyPageSize"
            class="decoy-pager"
            :total="decoyTotal"
            :page-sizes="[6, 8, 12]"
            layout="total, sizes, prev, pager, next"
            size="small"
            background
            @current-change="loadDecoyTemplatesPage"
            @size-change="onDecoyPageSizeChange"
          />
        </el-card>
      </el-col>

      <el-col :xs="24" :lg="12">
        <el-card shadow="never" class="settings-card settings-card--rules">
          <template #header>
            <div class="rules-header">
              <span class="settings-card__title">Agent 噪声过滤规则</span>
              <span class="rules-hint">心跳下发，Agent 自动过滤</span>
            </div>
          </template>
          <el-form label-width="100px" label-position="top" class="rules-form" v-loading="noiseLoading">
            <el-form-item label="过滤域名">
              <div class="tag-list-wrap">
                <el-tag v-for="(t, i) in noiseForm.hosts" :key="i" closable size="small" @close="noiseForm.hosts.splice(i, 1)">{{ t }}</el-tag>
                <el-input v-model="noiseNewHost" size="small" class="tag-input" placeholder="输入域名后回车" @keyup.enter="addNoiseTag('hosts', noiseNewHost); noiseNewHost = ''" />
              </div>
            </el-form-item>
            <el-form-item label="过滤域名前缀">
              <div class="tag-list-wrap">
                <el-tag v-for="(t, i) in noiseForm.host_prefixes" :key="i" closable size="small" type="warning" @close="noiseForm.host_prefixes.splice(i, 1)">{{ t }}</el-tag>
                <el-input v-model="noiseNewPrefix" size="small" class="tag-input" placeholder="如 analytics." @keyup.enter="addNoiseTag('host_prefixes', noiseNewPrefix); noiseNewPrefix = ''" />
              </div>
            </el-form-item>
            <el-form-item label="过滤路径关键词">
              <div class="tag-list-wrap">
                <el-tag v-for="(t, i) in noiseForm.path_markers" :key="i" closable size="small" type="info" @close="noiseForm.path_markers.splice(i, 1)">{{ t }}</el-tag>
                <el-input v-model="noiseNewPath" size="small" class="tag-input" placeholder="如 /beacon" @keyup.enter="addNoiseTag('path_markers', noiseNewPath); noiseNewPath = ''" />
              </div>
            </el-form-item>
          </el-form>
          <div class="rules-actions">
            <el-button size="small" :loading="noiseLoading" @click="loadNoiseConfig">重新读取</el-button>
            <el-button type="primary" size="small" :loading="noiseSaving" @click="saveNoiseConfig">保存</el-button>
          </div>
        </el-card>
      </el-col>
      <el-col :xs="24" :lg="12">
        <el-card shadow="never" class="settings-card settings-card--rules">
          <template #header>
            <div class="rules-header">
              <span class="settings-card__title">MITM 直出路由规则</span>
              <span class="rules-hint">下载工具包时自动打包</span>
            </div>
          </template>
          <el-form label-width="100px" label-position="top" class="rules-form" v-loading="routingLoading">
            <el-form-item label="直出域名后缀（CDN 等无需走 Agent）">
              <div class="tag-list-wrap">
                <el-tag v-for="(t, i) in routingForm.direct_suffixes" :key="i" closable size="small" type="success" @close="routingForm.direct_suffixes.splice(i, 1)">{{ t }}</el-tag>
                <el-input v-model="routingNewDSuffix" size="small" class="tag-input" placeholder="如 .cdn.com" @keyup.enter="addRoutingTag('direct_suffixes', routingNewDSuffix); routingNewDSuffix = ''" />
              </div>
            </el-form-item>
            <el-form-item label="直出精确域名">
              <div class="tag-list-wrap">
                <el-tag v-for="(t, i) in routingForm.direct_hosts" :key="i" closable size="small" type="success" @close="routingForm.direct_hosts.splice(i, 1)">{{ t }}</el-tag>
                <el-input v-model="routingNewDHost" size="small" class="tag-input" placeholder="如 fonts.googleapis.com" @keyup.enter="addRoutingTag('direct_hosts', routingNewDHost); routingNewDHost = ''" />
              </div>
            </el-form-item>
            <el-form-item label="强制走 Agent 的域名后缀（内网等）">
              <div class="tag-list-wrap">
                <el-tag v-for="(t, i) in routingForm.agent_only_suffixes" :key="i" closable size="small" type="danger" @close="routingForm.agent_only_suffixes.splice(i, 1)">{{ t }}</el-tag>
                <el-input v-model="routingNewASuffix" size="small" class="tag-input" placeholder="如 .internal" @keyup.enter="addRoutingTag('agent_only_suffixes', routingNewASuffix); routingNewASuffix = ''" />
              </div>
            </el-form-item>
            <el-form-item label="强制走 Agent 的精确域名">
              <div class="tag-list-wrap">
                <el-tag v-for="(t, i) in routingForm.agent_only_hosts" :key="i" closable size="small" type="danger" @close="routingForm.agent_only_hosts.splice(i, 1)">{{ t }}</el-tag>
                <el-input v-model="routingNewAHost" size="small" class="tag-input" placeholder="如 intranet.corp" @keyup.enter="addRoutingTag('agent_only_hosts', routingNewAHost); routingNewAHost = ''" />
              </div>
            </el-form-item>
          </el-form>
          <div class="rules-actions">
            <el-button size="small" :loading="routingLoading" @click="loadRoutingConfig">重新读取</el-button>
            <el-button type="primary" size="small" :loading="routingSaving" @click="saveRoutingConfig">保存</el-button>
          </div>
        </el-card>
      </el-col>
    </el-row>

    <el-dialog
      v-model="decoyDialogVisible"
      :title="decoyEditingId ? '编辑伪装模板' : '新建伪装模板'"
      width="720px"
      destroy-on-close
      @closed="resetDecoyDialog"
    >
      <el-form label-width="88px">
        <el-form-item label="模板名称" required>
          <el-input v-model="decoyForm.name" maxlength="80" show-word-limit placeholder="便于识别的名称" />
        </el-form-item>
        <el-form-item label="HTML" required>
          <el-input
            v-model="decoyForm.html"
            type="textarea"
            :rows="14"
            placeholder="粘贴完整单个 HTML 文档（须含标签）"
            class="decoy-html-textarea"
          />
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="decoyDialogVisible = false">取消</el-button>
        <el-button type="primary" :loading="decoySaving" @click="saveDecoyTemplate">保存</el-button>
      </template>
    </el-dialog>
  </div>
</template>

<script setup lang="ts">
import { reactive, ref, onMounted } from 'vue'
import { ElMessage, ElMessageBox } from 'element-plus'
import { consoleApi, type DecoyTemplateSummary } from '../api/console'
import { useSiteStore } from '../store/siteStore'

const site = useSiteStore()

const loading = ref(true)
const saving = ref(false)

const form = reactive({
  login_path_hidden: false,
  login_path: '/login',
  decoy_template: 'nginx',
})

const decoyTemplatesPage = ref<DecoyTemplateSummary[]>([])
const decoySelectOptions = ref<{ id: string; name: string }[]>([])
const decoyPage = ref(1)
const decoyPageSize = ref(8)
const decoyTotal = ref(0)
const decoyListLoading = ref(false)
const decoyDialogVisible = ref(false)
const decoyEditingId = ref<string | null>(null)
const decoySaving = ref(false)
const decoyForm = reactive({ name: '', html: '' })
const redirectInput = ref('')

const noiseLoading = ref(false)
const noiseSaving = ref(false)
const noiseForm = reactive({ hosts: [] as string[], host_prefixes: [] as string[], path_markers: [] as string[] })
const noiseNewHost = ref('')
const noiseNewPrefix = ref('')
const noiseNewPath = ref('')

const routingLoading = ref(false)
const routingSaving = ref(false)
const routingForm = reactive({ direct_suffixes: [] as string[], direct_hosts: [] as string[], agent_only_suffixes: [] as string[], agent_only_hosts: [] as string[] })
const routingNewDSuffix = ref('')
const routingNewDHost = ref('')
const routingNewASuffix = ref('')
const routingNewAHost = ref('')

function addNoiseTag(field: 'hosts' | 'host_prefixes' | 'path_markers', val: string) {
  const v = val.trim()
  if (v && !noiseForm[field].includes(v)) noiseForm[field].push(v)
}
function addRoutingTag(field: 'direct_suffixes' | 'direct_hosts' | 'agent_only_suffixes' | 'agent_only_hosts', val: string) {
  const v = val.trim()
  if (v && !routingForm[field].includes(v)) routingForm[field].push(v)
}

async function loadNoiseConfig() {
  noiseLoading.value = true
  try {
    const r = await consoleApi.getNoiseConfig()
    const ru = r.rules || {} as any
    noiseForm.hosts = Array.isArray(ru.hosts) ? [...ru.hosts] : []
    noiseForm.host_prefixes = Array.isArray(ru.host_prefixes) ? [...ru.host_prefixes] : []
    noiseForm.path_markers = Array.isArray(ru.path_markers) ? [...ru.path_markers] : []
  } catch { ElMessage.error('读取失败') } finally { noiseLoading.value = false }
}
async function saveNoiseConfig() {
  noiseSaving.value = true
  try {
    await consoleApi.putNoiseConfig({ hosts: noiseForm.hosts, host_prefixes: noiseForm.host_prefixes, path_markers: noiseForm.path_markers })
    ElMessage.success('已保存')
  } catch { ElMessage.error('保存失败') } finally { noiseSaving.value = false }
}
async function loadRoutingConfig() {
  routingLoading.value = true
  try {
    const r = await consoleApi.getRoutingConfig()
    const ru = r.rules || {} as any
    routingForm.direct_suffixes = Array.isArray(ru.direct_suffixes) ? [...ru.direct_suffixes] : []
    routingForm.direct_hosts = Array.isArray(ru.direct_hosts) ? [...ru.direct_hosts] : []
    routingForm.agent_only_suffixes = Array.isArray(ru.agent_only_suffixes) ? [...ru.agent_only_suffixes] : []
    routingForm.agent_only_hosts = Array.isArray(ru.agent_only_hosts) ? [...ru.agent_only_hosts] : []
  } catch { ElMessage.error('读取失败') } finally { routingLoading.value = false }
}
async function saveRoutingConfig() {
  routingSaving.value = true
  try {
    await consoleApi.putRoutingConfig({
      direct_suffixes: routingForm.direct_suffixes,
      direct_hosts: routingForm.direct_hosts,
      agent_only_suffixes: routingForm.agent_only_suffixes,
      agent_only_hosts: routingForm.agent_only_hosts,
    })
    ElMessage.success('已保存')
  } catch { ElMessage.error('保存失败') } finally { routingSaving.value = false }
}

function isDecoyInUse(row: DecoyTemplateSummary) {
  const sel = String(form.decoy_template || '')
    .trim()
    .toLowerCase()
  return sel === row.id.toLowerCase()
}

async function loadDecoySelectOptions() {
  try {
    const r = await consoleApi.listDecoyTemplates({ for_select: true })
    const raw = Array.isArray(r.items) ? r.items : []
    decoySelectOptions.value = raw.map((it) => ({
      id: String((it as { id?: string }).id || ''),
      name: String((it as { name?: string }).name || ''),
    }))
  } catch {
    decoySelectOptions.value = []
  }
}

async function loadDecoyTemplatesPage() {
  decoyListLoading.value = true
  try {
    const r = await consoleApi.listDecoyTemplates({
      page: decoyPage.value,
      page_size: decoyPageSize.value,
    })
    decoyTotal.value = Number(r.total) || 0
    decoyTemplatesPage.value = Array.isArray(r.items) ? r.items : []
    const maxPage = Math.max(1, Math.ceil(decoyTotal.value / decoyPageSize.value) || 1)
    if (decoyPage.value > maxPage) {
      decoyPage.value = maxPage
      return loadDecoyTemplatesPage()
    }
  } catch {
    decoyTemplatesPage.value = []
    decoyTotal.value = 0
  } finally {
    decoyListLoading.value = false
  }
}

function onDecoyPageSizeChange() {
  decoyPage.value = 1
  void loadDecoyTemplatesPage()
}

async function refreshDecoyAll() {
  await loadDecoySelectOptions()
  await loadDecoyTemplatesPage()
}

function formatDecoyTime(ts: number | undefined) {
  if (ts == null || !Number.isFinite(ts)) return '—'
  try {
    return new Date(ts * 1000).toLocaleString()
  } catch {
    return '—'
  }
}

function resetDecoyDialog() {
  decoyEditingId.value = null
  decoyForm.name = ''
  decoyForm.html = ''
}

async function openDecoyDialog(row?: DecoyTemplateSummary) {
  resetDecoyDialog()
  if (row?.id) {
    decoyEditingId.value = row.id
    decoySaving.value = true
    try {
      const r = await consoleApi.getDecoyTemplate(row.id)
      decoyForm.name = r.name || ''
      decoyForm.html = r.html || ''
    } catch {
      ElMessage.error('加载模板失败')
      return
    } finally {
      decoySaving.value = false
    }
  }
  decoyDialogVisible.value = true
}

function validateDecoyHtml(html: string): string | null {
  const t = html.trim()
  if (!t) return '请粘贴 HTML 内容'
  if (t.length > 600 * 1024) return 'HTML 过长（建议不超过 512KB）'
  if (!t.includes('<') || !t.includes('>')) return '内容需为 HTML（须包含标签）'
  return null
}

async function saveDecoyTemplate() {
  const err = validateDecoyHtml(decoyForm.html)
  if (err) {
    ElMessage.warning(err)
    return
  }
  const name = decoyForm.name.trim()
  if (!name) {
    ElMessage.warning('请填写模板名称')
    return
  }
  decoySaving.value = true
  try {
    if (decoyEditingId.value) {
      await consoleApi.patchDecoyTemplate(decoyEditingId.value, {
        name,
        html: decoyForm.html.trim(),
      })
      ElMessage.success('已更新模板')
    } else {
      await consoleApi.createDecoyTemplate({ name, html: decoyForm.html.trim() })
      ElMessage.success('已创建模板')
    }
    decoyDialogVisible.value = false
    await loadDecoySelectOptions()
    await loadDecoyTemplatesPage()
    const s = await consoleApi.getSiteSettings()
    form.decoy_template = s.decoy_template || 'nginx'
  } catch {
    /* 拦截器 */
  } finally {
    decoySaving.value = false
  }
}

async function onDeleteDecoy(row: DecoyTemplateSummary) {
  if (isDecoyInUse(row)) {
    ElMessage.warning('该模板正被站点使用，请先在左侧更换根路径伪装模板')
    return
  }
  try {
    await ElMessageBox.confirm(`确定删除模板「${row.name}」？此操作不可恢复。`, '删除确认', {
      type: 'warning',
      confirmButtonText: '删除',
      cancelButtonText: '取消',
    })
  } catch {
    return
  }
  try {
    await consoleApi.deleteDecoyTemplate(row.id)
    ElMessage.success('已删除')
    await loadDecoySelectOptions()
    await loadDecoyTemplatesPage()
  } catch {
    /* 409 等由拦截器提示 */
  }
}

onMounted(async () => {
  try {
    const s = await consoleApi.getSiteSettings()
    form.login_path_hidden = s.login_path_hidden
    form.login_path = s.login_path || '/login'
    form.decoy_template = s.decoy_template || 'nginx'
    redirectInput.value = s.anonymous_root_redirect_url || ''
    site.applyConfig(s)
  } catch {
    ElMessage.error('加载设置失败')
  } finally {
    loading.value = false
  }
  void loadDecoySelectOptions()
  void loadDecoyTemplatesPage()
  void loadNoiseConfig()
  void loadRoutingConfig()
})

async function saveSite() {
  saving.value = true
  try {
    const s = await consoleApi.patchSiteSettings({
      login_path_hidden: form.login_path_hidden,
      login_path: form.login_path.trim() || '/login',
      decoy_template: form.decoy_template,
      anonymous_root_redirect_url: redirectInput.value.trim() || null,
    })
    site.applyConfig(s)
    ElMessage.success('已保存')
    void loadDecoyTemplatesPage()
  } catch {
    /* 拦截器 */
  } finally {
    saving.value = false
  }
}
</script>

<style scoped>
.form-hint {
  font-size: 12px;
  color: #64748b;
  line-height: 1.45;
}

.decoy-tpl-toolbar {
  margin-bottom: 12px;
  display: flex;
  gap: 8px;
  flex-wrap: wrap;
}

.settings-card--decoy :deep(.el-card__body) {
  padding-top: 16px;
}

.decoy-card-grid-wrap {
  min-height: 120px;
}

.decoy-card-grid {
  width: 100%;
}

.decoy-mini-card {
  border-radius: 10px;
  margin-bottom: 2px;
}

.decoy-mini-card :deep(.el-card__body) {
  padding: 12px 14px;
}

.decoy-mini-card__head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 8px;
  margin-bottom: 8px;
}

.decoy-mini-card__title {
  font-weight: 600;
  font-size: 14px;
  color: #0f172a;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.decoy-mini-card__meta {
  display: flex;
  flex-direction: column;
  gap: 4px;
  margin-bottom: 10px;
}

.decoy-mini-card__id {
  font-size: 11px;
  color: #64748b;
  word-break: break-all;
  line-height: 1.35;
}

.decoy-mini-card__time {
  font-size: 12px;
  color: #94a3b8;
}

.decoy-mini-card__actions {
  display: flex;
  align-items: center;
  gap: 4px;
  flex-wrap: wrap;
}

.decoy-del-wrap {
  display: inline-flex;
}

.decoy-pager {
  margin-top: 14px;
  justify-content: flex-end;
  flex-wrap: wrap;
}

.decoy-html-textarea :deep(textarea) {
  font-family: ui-monospace, SFMono-Regular, Menlo, Monaco, Consolas, monospace;
  font-size: 12px;
}

.settings-page.page-enterprise {
  max-width: 1120px;
  margin: 0 auto;
  padding: 0 4px 32px;
}

.page-head {
  margin-bottom: 24px;
  padding: 4px 0 0;
}

.page-head__main h1 {
  margin: 0;
  font-size: 1.4rem;
  font-weight: 700;
  color: #0f172a;
  letter-spacing: -0.02em;
  line-height: 1.25;
}

.settings-grid {
  align-items: stretch;
}

.settings-grid :deep(.el-col) {
  display: flex;
  flex-direction: column;
  margin-bottom: 24px;
}

.settings-grid :deep(.el-col:last-child) {
  margin-bottom: 0;
}

.settings-card {
  border-radius: 14px;
  border: 1px solid #e2e8f0;
  box-shadow: 0 1px 3px rgba(15, 23, 42, 0.06);
  flex: 1;
  margin-bottom: 0;
}

.settings-card :deep(.el-card__header) {
  padding: 16px 22px;
  border-bottom: 1px solid #f1f5f9;
  font-weight: 600;
  font-size: 0.95rem;
  color: #0f172a;
}

.settings-card :deep(.el-card__body) {
  padding: 22px 22px 24px;
}

.settings-card__title {
  letter-spacing: -0.01em;
}

.settings-form :deep(.el-form-item) {
  margin-bottom: 20px;
}

.settings-form :deep(.el-form-item:last-child) {
  margin-bottom: 0;
}

.settings-form--site :deep(.el-form-item__label) {
  color: #475569;
  font-weight: 500;
  line-height: 22px;
  padding-right: 16px;
  align-items: flex-start;
  height: auto !important;
  padding-top: 6px;
}

.settings-form--site :deep(.el-form-item__content) {
  line-height: 1.5;
  align-items: flex-start;
}

.field-stack {
  display: flex;
  flex-direction: column;
  align-items: flex-start;
  gap: 0;
  width: 100%;
  max-width: 520px;
}

.switch-row {
  min-height: 32px;
  display: flex;
  align-items: center;
}

.input-constrained {
  width: 100%;
  max-width: 360px;
}

.input-constrained--wide {
  max-width: 100%;
}

.settings-form__actions {
  margin-top: 8px;
  margin-bottom: 0 !important;
  padding-top: 4px;
}

.settings-form__actions :deep(.el-form-item__content) {
  margin-left: 0 !important;
}

.settings-form--site .settings-form__actions {
  margin-top: 12px;
}

.settings-card--rules {
  margin-top: 0;
}

.rules-header {
  display: flex;
  align-items: baseline;
  gap: 10px;
  flex-wrap: wrap;
}

.rules-hint {
  font-size: 12px;
  color: #94a3b8;
  font-weight: 400;
}

.rules-form :deep(.el-form-item__label) {
  font-size: 13px;
  font-weight: 500;
  color: #475569;
  padding-bottom: 4px;
}

.rules-form :deep(.el-form-item) {
  margin-bottom: 14px;
}

.tag-list-wrap {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 6px;
  padding: 8px 10px;
  background: #f8fafc;
  border: 1px solid #e2e8f0;
  border-radius: 8px;
  min-height: 38px;
  width: 100%;
}

.tag-list-wrap .el-tag {
  max-width: 260px;
  overflow: hidden;
  text-overflow: ellipsis;
}

.tag-input {
  flex: 1;
  min-width: 140px;
  max-width: 220px;
}

.tag-input :deep(.el-input__wrapper) {
  box-shadow: none !important;
  background: transparent;
  padding: 0 4px;
}

.tag-input :deep(.el-input__inner) {
  font-size: 12px;
}

.rules-actions {
  margin-top: 12px;
  display: flex;
  gap: 8px;
  justify-content: flex-end;
}

</style>
