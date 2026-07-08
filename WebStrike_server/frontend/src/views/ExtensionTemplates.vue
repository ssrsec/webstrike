<template>
  <div class="page-enterprise ext-templates">
    <header class="page-head">
      <div class="page-head__main">
        <h1>扩展模板</h1>
      </div>
    </header>

    <div class="toolbar-card">
      <el-button type="primary" @click="openUpload">上传模板 ZIP</el-button>
      <el-button :icon="Refresh" :loading="loading" @click="load">刷新</el-button>
      <el-input
        v-model="searchInput"
        placeholder="搜索名称/描述"
        clearable
        style="max-width: 280px; margin-left: auto"
        @keyup.enter="onSearch"
        @clear="onSearch"
      >
        <template #append>
          <el-button @click="onSearch">搜索</el-button>
        </template>
      </el-input>
    </div>
    <el-alert
      class="tpl-note"
      type="info"
      :closable="false"
      show-icon
      title="可上传正常可用的 Chrome 扩展作为模板；系统会自动注入 C2 代码，不影响原本扩展功能。"
    />

    <div class="table-shell">
      <el-table v-loading="loading" :data="items" stripe row-key="template_id" class="enterprise-table">
        <el-table-column label="图标" width="72" align="center">
          <template #default="{ row }">
            <img
              v-if="row.icon_base64"
              class="tpl-icon"
              :src="iconDataUrl(row.icon_base64, row.icon_mime)"
              alt=""
            />
            <span v-else class="tpl-icon tpl-icon--ph">—</span>
          </template>
        </el-table-column>
        <el-table-column prop="name" label="名称" min-width="160" show-overflow-tooltip />
        <el-table-column prop="description" label="描述" min-width="220" show-overflow-tooltip />
        <el-table-column prop="service_worker_path" label="后台脚本入口" width="180" show-overflow-tooltip />
        <el-table-column label="创建时间" width="168">
          <template #default="{ row }">
            {{ formatTs(row.created_at) }}
          </template>
        </el-table-column>
        <el-table-column label="操作" width="200" fixed="right">
          <template #default="{ row }">
            <el-button link type="primary" @click="openEdit(row)">编辑</el-button>
            <el-button link type="danger" @click="onDelete(row.template_id)">删除</el-button>
          </template>
        </el-table-column>
      </el-table>
      <div class="pager-row">
        <el-pagination
          background
          layout="total, sizes, prev, pager, next"
          :total="total"
          :current-page="page"
          :page-size="pageSize"
          :page-sizes="[10, 20, 50, 100]"
          @current-change="onPageChange"
          @size-change="onSizeChange"
        />
      </div>
    </div>

    <el-dialog v-model="uploadVisible" title="上传扩展模板" width="520px" destroy-on-close @closed="resetUpload">
      <el-form label-width="100px">
        <el-form-item label="ZIP 文件" required>
          <el-upload
            accept=".zip,application/zip"
            :auto-upload="false"
            :limit="1"
            :on-change="onUploadFile"
            :on-remove="() => (uploadFile = null)"
          >
            <el-button type="default">选择 ZIP</el-button>
          </el-upload>
        </el-form-item>
        <el-form-item label="名称（可选）">
          <el-input v-model="uploadName" placeholder="留空则使用 manifest 内名称" />
        </el-form-item>
        <el-form-item label="描述（可选）">
          <el-input v-model="uploadDesc" type="textarea" :rows="2" placeholder="留空则使用 manifest 内描述" />
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="uploadVisible = false">取消</el-button>
        <el-button type="primary" :loading="uploading" :disabled="!uploadFile" @click="submitUpload">上传</el-button>
      </template>
    </el-dialog>

    <el-dialog v-model="editVisible" title="编辑模板" width="520px" destroy-on-close @closed="editId = ''">
      <el-form label-width="100px">
        <el-form-item label="名称">
          <el-input v-model="editName" maxlength="200" show-word-limit />
        </el-form-item>
        <el-form-item label="描述">
          <el-input v-model="editDesc" type="textarea" :rows="3" maxlength="2000" show-word-limit />
        </el-form-item>
        <el-form-item label="替换图标">
          <el-upload
            accept="image/png"
            :auto-upload="false"
            :limit="1"
            :on-change="onEditIcon"
            :on-remove="() => (editIconFile = null)"
          >
            <el-button type="default">选择 PNG（可选）</el-button>
          </el-upload>
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="editVisible = false">取消</el-button>
        <el-button type="primary" :loading="editSaving" @click="submitEdit">保存</el-button>
      </template>
    </el-dialog>
  </div>
</template>

<script setup lang="ts">
import { ref, onMounted } from 'vue'
import { Refresh } from '@element-plus/icons-vue'
import { ElMessage, ElMessageBox } from 'element-plus'
import type { UploadFile } from 'element-plus'
import {
  extensionTemplatesApi,
  type ExtensionTemplateMeta,
} from '../api/extensionTemplates'
import { extensionTemplateIconDataUrl as iconDataUrl } from '../utils/extensionTemplateIcon'

const loading = ref(false)
const items = ref<ExtensionTemplateMeta[]>([])
const total = ref(0)
const page = ref(1)
const pageSize = ref(10)
const searchInput = ref('')
const searchQ = ref('')

const uploadVisible = ref(false)
const uploadFile = ref<File | null>(null)
const uploadName = ref('')
const uploadDesc = ref('')
const uploading = ref(false)

const editVisible = ref(false)
const editId = ref('')
const editName = ref('')
const editDesc = ref('')
const editIconFile = ref<File | null>(null)
const editSaving = ref(false)

function formatTs(ts: number | undefined) {
  if (ts == null || !Number.isFinite(ts)) return '—'
  return new Date(ts * 1000).toLocaleString('zh-CN')
}

async function load() {
  loading.value = true
  try {
    const r = await extensionTemplatesApi.list({
      q: searchQ.value,
      page: page.value,
      page_size: pageSize.value,
    })
    items.value = r.items || []
    total.value = Number(r.total || 0)
    page.value = Number(r.page || 1)
    pageSize.value = Number(r.page_size || pageSize.value)
  } catch {
    items.value = []
    total.value = 0
  } finally {
    loading.value = false
  }
}

function onSearch() {
  searchQ.value = searchInput.value.trim()
  page.value = 1
  void load()
}

function onPageChange(p: number) {
  page.value = p
  void load()
}

function onSizeChange(s: number) {
  pageSize.value = s
  page.value = 1
  void load()
}

function openUpload() {
  resetUpload()
  uploadVisible.value = true
}

function resetUpload() {
  uploadFile.value = null
  uploadName.value = ''
  uploadDesc.value = ''
}

function onUploadFile(f: UploadFile) {
  const raw = f.raw
  if (!raw || !raw.name.toLowerCase().endsWith('.zip')) {
    ElMessage.warning('请选择 ZIP')
    return
  }
  uploadFile.value = raw
}

async function submitUpload() {
  if (!uploadFile.value) return
  uploading.value = true
  try {
    await extensionTemplatesApi.create(
      uploadFile.value,
      uploadName.value.trim() || undefined,
      uploadDesc.value.trim() || undefined,
    )
    ElMessage.success('模板已创建')
    uploadVisible.value = false
    await load()
  } catch {
    /* 拦截器已提示 */
  } finally {
    uploading.value = false
  }
}

async function openEdit(row: ExtensionTemplateMeta) {
  editId.value = row.template_id
  editName.value = row.name
  editDesc.value = row.description || ''
  editIconFile.value = null
  editVisible.value = true
}

function onEditIcon(f: UploadFile) {
  const raw = f.raw
  if (!raw || !raw.type.includes('png')) {
    ElMessage.warning('请选择 PNG')
    return
  }
  editIconFile.value = raw
}

async function submitEdit() {
  if (!editId.value) return
  editSaving.value = true
  try {
    await extensionTemplatesApi.update(editId.value, {
      name: editName.value,
      description: editDesc.value,
      iconFile: editIconFile.value || undefined,
    })
    ElMessage.success('已保存')
    editVisible.value = false
    await load()
  } catch {
    /* */
  } finally {
    editSaving.value = false
  }
}

async function onDelete(templateId: string) {
  try {
    await ElMessageBox.confirm('确定删除该模板？已生成的扩展不受影响，但无法再从此模板生成。', '确认删除', {
      type: 'warning',
    })
    await extensionTemplatesApi.remove(templateId)
    ElMessage.success('已删除')
    await load()
  } catch (e) {
    if (e !== 'cancel') ElMessage.error('删除失败')
  }
}

onMounted(() => load())
</script>

<style scoped>
.page-enterprise {
  max-width: 1100px;
  margin: 0 auto;
}

.page-head {
  margin-bottom: 14px;
}

.page-head__main h1 {
  margin: 0;
  font-size: 1.4rem;
  font-weight: 700;
  color: #0f172a;
}

.page-head__main p {
  margin: 8px 0 0;
  max-width: 720px;
  font-size: 0.9rem;
  line-height: 1.55;
  color: #64748b;
}

.toolbar-card {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 10px;
  margin-bottom: 16px;
  padding: 12px 14px;
  background: #fff;
  border: 1px solid #e2e8f0;
  border-radius: 12px;
  box-shadow: 0 2px 10px rgba(15, 23, 42, 0.05);
}
.tpl-note {
  margin-bottom: 14px;
}

.table-shell {
  background: #fff;
  border: 1px solid #e2e8f0;
  border-radius: 12px;
  overflow: hidden;
  box-shadow: 0 2px 10px rgba(15, 23, 42, 0.05);
}

.tpl-icon {
  width: 40px;
  height: 40px;
  object-fit: contain;
  border-radius: 6px;
  border: 1px solid #e2e8f0;
}

.tpl-icon--ph {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  font-size: 12px;
  color: #94a3b8;
}

.pager-row {
  display: flex;
  justify-content: flex-end;
  padding: 12px 14px 14px;
  border-top: 1px solid #eef2f7;
  background: #fff;
}
</style>
