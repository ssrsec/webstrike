<template>
  <div class="page-enterprise data-hub">
    <header class="page-head">
      <div class="page-head__main">
        <h1>任务结果</h1>
      </div>
    </header>

    <el-card class="panel">
      <el-form label-width="100px">
        <el-form-item label="选择终端" required>
          <div class="row picker-row">
            <el-select
              v-model="agentId"
              class="agent-picker-wide"
              filterable
              remote
              clearable
              allow-create
              default-first-option
              reserve-keyword
              placeholder="搜索或选最近活跃；可粘贴内部 ID"
              :loading="lookupLoading"
              :remote-method="runLookup"
              popper-append-to-body
              popper-class="agent-select-dropdown"
              @focus="ensureLoaded"
              @change="onAgentChange"
            >
              <el-option
                v-for="a in options"
                :key="a.agent_id"
                :label="formatAgentDropdownOneLine(a)"
                :value="a.agent_id"
              />
            </el-select>
            <el-button :icon="Refresh" circle @click="reload" :loading="busy" title="刷新数据" />
          </div>
        </el-form-item>
      </el-form>

      <div v-if="agentId" class="filters-bar">
        <el-select v-model="taskStatusFilter" placeholder="状态" clearable style="width: 130px">
          <el-option label="全部状态" value="" />
          <el-option label="待处理" value="pending" />
          <el-option label="执行中" value="processing" />
          <el-option label="已完成" value="completed" />
          <el-option label="失败" value="failed" />
        </el-select>
        <el-input
          v-model="taskSearch"
          placeholder="筛选：任务 ID / 动作关键字"
          clearable
          style="width: 260px"
        />
        <el-button type="primary" plain :loading="exporting" @click="exportVault">导出全部回传 JSON</el-button>
      </div>

      <el-table :data="taskRows" v-loading="busy" stripe class="mt" empty-text="请先选择终端并刷新">
        <el-table-column label="任务 ID" min-width="140">
          <template #default="{ row }">
            <el-tooltip :content="row.task_id" placement="top">
              <span class="mono id-trunc">{{ shortTaskId(row.task_id) }}</span>
            </el-tooltip>
          </template>
        </el-table-column>
        <el-table-column label="终端" min-width="200" show-overflow-tooltip>
          <template #default="{ row }">
            {{ formatAgentCell(row) }}
          </template>
        </el-table-column>
        <el-table-column label="动作" min-width="140" show-overflow-tooltip>
          <template #default="{ row }">
            {{ taskActionLabel(row) }}
          </template>
        </el-table-column>
        <el-table-column label="状态" width="100" align="center">
          <template #default="{ row }">
            <el-tag :type="statusTagType(row.status)" size="small">
              {{ statusLabel(row.status) }}
            </el-tag>
          </template>
        </el-table-column>
        <el-table-column label="创建时间" width="168">
          <template #default="{ row }">
            {{ formatTime(row.created_at) }}
          </template>
        </el-table-column>
        <el-table-column label="操作" width="200" fixed="right">
          <template #default="{ row }">
            <el-button
              v-if="vaultByTaskId.get(row.task_id)"
              link
              type="primary"
              size="small"
              @click="openVault(vaultByTaskId.get(row.task_id)!)"
            >
              查看回传
            </el-button>
            <el-text v-else type="info" size="small">—</el-text>
            <el-button link type="info" size="small" @click="openPayload(row)">载荷</el-button>
          </template>
        </el-table-column>
      </el-table>
      <div class="table-pager" v-if="agentId">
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

    <el-dialog v-model="payloadDlg" title="任务载荷" width="640px" destroy-on-close>
      <template #header>
        <div style="display: flex; align-items: center; justify-content: space-between; width: 100%">
          <span>任务载荷</span>
          <el-button type="primary" size="small" @click="copyPayloadJson">复制</el-button>
        </div>
      </template>
      <pre class="json-pre">{{ payloadJson }}</pre>
    </el-dialog>
    <el-dialog v-model="vaultDlg" title="回传数据" width="960px" destroy-on-close class="vault-dialog">
      <template #header>
        <div style="display: flex; align-items: center; justify-content: space-between; width: 100%">
          <span>回传数据</span>
          <el-button type="primary" size="small" @click="copyVaultJson">复制</el-button>
        </div>
      </template>
      <div v-if="vaultImageUrl" class="vault-image-section">
        <div class="vault-image-preview-wrap">
          <el-image
            :src="vaultImageUrl"
            fit="contain"
            class="vault-image-preview"
            :preview-src-list="[vaultImageUrl]"
            preview-teleported
            hide-on-click-modal
          />
        </div>
        <div v-if="vaultImageMeta" class="vault-image-meta">
          <div class="meta-line">URL: {{ vaultImageMeta.url || '—' }}</div>
          <div class="meta-line">Tab ID: {{ vaultImageMeta.tab_id ?? '—' }}</div>
          <div class="meta-line">
            时间: {{ vaultImageMeta.timestamp ? new Date(vaultImageMeta.timestamp).toLocaleString('zh-CN') : '—' }}
          </div>
        </div>
      </div>

      <div v-if="vaultSections.length" class="vault-formatted-section">
        <div v-for="sec in vaultSections" :key="sec.id" class="vault-section">
          <h4 class="vault-section-title">{{ sec.title }}</h4>

          <!-- 步骤失败 -->
          <template v-if="sec.kind === 'error_block'">
            <el-alert type="error" title="本步执行失败" :closable="false" show-icon class="mb-2" />
            <pre class="json-pre-small">{{ formatJson(sec.payload) }}</pre>
          </template>

          <!-- Cookies -->
          <template v-else-if="sec.kind === 'cookies'">
            <div class="vault-inline-meta">
              <el-tag size="small">共 {{ sec.count }} 条</el-tag>
              <el-tag v-if="sec.note" type="info" size="small" class="ml-1">限定域 {{ sec.note }}</el-tag>
              <el-tag v-if="sec.code" type="warning" size="small" class="ml-1">{{ sec.code }}</el-tag>
            </div>
            <template v-if="sec.rows.length">
              <el-table :data="pagedSlice(sec.id, sec.rows)" size="small" stripe max-height="320" class="mt-2">
                <el-table-column prop="domain" label="域名" min-width="140" show-overflow-tooltip />
                <el-table-column prop="name" label="名称" min-width="120" show-overflow-tooltip />
                <el-table-column prop="value" label="值" min-width="200" show-overflow-tooltip />
                <el-table-column prop="path" label="路径" width="90" show-overflow-tooltip />
                <el-table-column label="属性" width="120" align="center">
                  <template #default="{ row }">
                    <el-tag v-if="row.secure" size="small" type="success">Secure</el-tag>
                    <el-tag v-if="row.httpOnly" size="small" class="ml-1">HttpOnly</el-tag>
                  </template>
                </el-table-column>
              </el-table>
              <el-pagination
                v-if="needVaultPager(sec.rows)"
                v-model:current-page="pagerState(sec.id).page"
                v-model:page-size="pagerState(sec.id).size"
                :page-sizes="[30, 50, 100, 200]"
                :total="sec.rows.length"
                layout="total, sizes, prev, pager, next"
                small
                class="vault-pagebar mt-2"
                background
              />
            </template>
            <el-empty v-else description="无 Cookie 数据" :image-size="64" />
          </template>

          <!-- 请求头 -->
          <template v-else-if="sec.kind === 'request_headers'">
            <div class="vault-inline-meta">
              <el-tag size="small">命中 {{ sec.headersView.count }} 条记录</el-tag>
              <el-tag v-if="sec.headersView.headerRows.length" type="success" size="small" class="ml-1">
                提取 {{ sec.headersView.headerRows.length }} 个头
              </el-tag>
              <el-tag v-if="sec.headersView.bufferTotal != null" type="info" size="small" class="ml-1">
                缓冲区 {{ sec.headersView.bufferTotal }}
              </el-tag>
              <el-tag v-if="sec.headersView.source" type="warning" size="small" class="ml-1">
                来源 {{ prettyHeaderSource(sec.headersView.source) }}
              </el-tag>
              <el-tag v-if="sec.headersView.code" type="danger" size="small" class="ml-1">
                {{ sec.headersView.code }}
              </el-tag>
            </div>
            <el-descriptions :column="1" border size="small" class="vault-kv mt-2">
              <el-descriptions-item label="目标 URL">
                <span class="break-all">{{ sec.headersView.targetUrl || '—' }}</span>
              </el-descriptions-item>
              <el-descriptions-item label="目标 Host">{{ sec.headersView.targetHost || '—' }}</el-descriptions-item>
              <el-descriptions-item label="最新命中">
                <span class="break-all">{{ sec.headersView.latestUrl || '—' }}</span>
                <span v-if="sec.headersView.latestMethod" class="ml-2 sub">{{ sec.headersView.latestMethod }}</span>
                <span v-if="sec.headersView.latestTabId != null" class="ml-2 sub">Tab {{ sec.headersView.latestTabId }}</span>
              </el-descriptions-item>
              <el-descriptions-item v-if="sec.headersView.detail" label="详情">
                <span class="text-danger">{{ sec.headersView.detail }}</span>
              </el-descriptions-item>
            </el-descriptions>
            <el-collapse class="mt-2">
              <el-collapse-item :title="`提取请求头（${sec.headersView.headerRows.length}）`" name="hdr">
                <template v-if="sec.headersView.headerRows.length">
                  <el-table
                    :data="pagedSlice(sec.id + ':hdr', sec.headersView.headerRows)"
                    size="small"
                    stripe
                    max-height="260"
                  >
                    <el-table-column label="头名" min-width="220" show-overflow-tooltip>
                      <template #default="{ row }">
                        <span class="mono">{{ row.key }}</span>
                        <el-tag v-if="row.level === 'critical'" type="danger" size="small" class="ml-1">鉴权关键</el-tag>
                        <el-tag v-else-if="row.level === 'important'" type="warning" size="small" class="ml-1">指纹关键</el-tag>
                      </template>
                    </el-table-column>
                    <el-table-column prop="value" label="值" min-width="360" show-overflow-tooltip />
                  </el-table>
                  <el-pagination
                    v-if="needVaultPager(sec.headersView.headerRows)"
                    v-model:current-page="pagerState(sec.id + ':hdr').page"
                    v-model:page-size="pagerState(sec.id + ':hdr').size"
                    :page-sizes="[30, 50, 100, 200]"
                    :total="sec.headersView.headerRows.length"
                    layout="total, sizes, prev, pager, next"
                    small
                    class="vault-pagebar mt-2"
                    background
                  />
                </template>
                <el-empty v-else description="未提取到请求头" :image-size="48" />
              </el-collapse-item>
              <el-collapse-item :title="`匹配样本（${sec.headersView.itemRows.length}）`" name="hits">
                <template v-if="sec.headersView.itemRows.length">
                  <el-table :data="pagedSlice(sec.id + ':hits', sec.headersView.itemRows)" size="small" stripe max-height="260">
                    <el-table-column prop="method" label="方法" width="90" />
                    <el-table-column prop="url" label="URL" min-width="260" show-overflow-tooltip />
                    <el-table-column prop="tab_id" label="Tab" width="80" align="center" />
                    <el-table-column prop="header_count" label="头数量" width="90" align="center" />
                    <el-table-column label="时间" width="170">
                      <template #default="{ row }">{{ formatVaultTime(row.timestamp) }}</template>
                    </el-table-column>
                  </el-table>
                  <el-pagination
                    v-if="needVaultPager(sec.headersView.itemRows)"
                    v-model:current-page="pagerState(sec.id + ':hits').page"
                    v-model:page-size="pagerState(sec.id + ':hits').size"
                    :page-sizes="[30, 50, 100, 200]"
                    :total="sec.headersView.itemRows.length"
                    layout="total, sizes, prev, pager, next"
                    small
                    class="vault-pagebar mt-2"
                    background
                  />
                </template>
                <el-empty v-else description="无匹配样本" :image-size="48" />
              </el-collapse-item>
            </el-collapse>
          </template>

          <!-- execute_js -->
          <template v-else-if="sec.kind === 'execute_js'">
            <el-descriptions :column="1" border size="small" class="vault-kv">
              <el-descriptions-item label="状态">
                <el-tag :type="sec.exec.success ? 'success' : 'danger'" size="small">
                  {{ sec.exec.success ? '成功' : '失败' }}
                </el-tag>
                <span v-if="sec.exec.error" class="ml-2 text-danger">{{ sec.exec.error }}</span>
              </el-descriptions-item>
              <el-descriptions-item label="目标标签页">
                <span class="mono">{{ sec.exec.tab_id ?? '—' }}</span>
                <div v-if="sec.exec.tab_title" class="sub-line">{{ sec.exec.tab_title }}</div>
                <div v-if="sec.exec.tab_url" class="sub-line break-all">{{ sec.exec.tab_url }}</div>
              </el-descriptions-item>
              <el-descriptions-item label="返回值类型">
                <el-tag size="small" type="info">{{ sec.exec.resultKind }}</el-tag>
                <span class="ml-2 sub">约 {{ sec.exec.resultChars }} 字符</span>
              </el-descriptions-item>
            </el-descriptions>
            <el-collapse class="mt-2">
              <el-collapse-item title="返回值摘要（可折叠）" name="prev">
                <pre class="json-pre-small">{{ sec.exec.preview || '—' }}</pre>
              </el-collapse-item>
              <el-collapse-item title="完整返回值 JSON" name="full">
                <pre class="json-pre-small">{{ sec.exec.fullJson }}</pre>
              </el-collapse-item>
            </el-collapse>
          </template>

          <!-- fetch_proxy -->
          <template v-else-if="sec.kind === 'fetch_proxy'">
            <el-descriptions :column="2" border size="small" class="vault-kv">
              <el-descriptions-item
                v-for="([k, v], i) in objectEntries(sec.record)"
                :key="i"
                :label="k"
                label-class-name="vault-kv-label"
              >
                <span class="vault-primitive">{{ primitiveStr(v) }}</span>
              </el-descriptions-item>
            </el-descriptions>
          </template>

          <!-- 历史 -->
          <template v-else-if="sec.kind === 'history'">
            <div class="vault-inline-meta">
              <el-tag size="small">共 {{ sec.count }} 条</el-tag>
              <el-tag v-if="sec.days != null" type="info" size="small" class="ml-1">近 {{ sec.days }} 天</el-tag>
            </div>
            <template v-if="sec.rows.length">
              <el-table :data="pagedSlice(sec.id, sec.rows)" size="small" stripe max-height="360" class="mt-2">
                <el-table-column prop="title" label="标题" min-width="160" show-overflow-tooltip />
                <el-table-column prop="url" label="URL" min-width="220" show-overflow-tooltip />
                <el-table-column prop="visitCount" label="访问次数" width="96" align="center" />
                <el-table-column prop="lastVisitTimeFmt" label="上次访问" width="168" />
              </el-table>
              <el-pagination
                v-if="needVaultPager(sec.rows)"
                v-model:current-page="pagerState(sec.id).page"
                v-model:page-size="pagerState(sec.id).size"
                :page-sizes="[30, 50, 100, 200]"
                :total="sec.rows.length"
                layout="total, sizes, prev, pager, next"
                small
                class="vault-pagebar mt-2"
                background
              />
            </template>
            <el-empty v-else description="无历史记录" :image-size="64" />
          </template>

          <!-- 书签树 -->
          <template v-else-if="sec.kind === 'bookmarks'">
            <el-tag size="small" class="mb-2">约 {{ sec.count }} 个书签节点</el-tag>
            <el-tree
              v-if="sec.tree.length"
              :data="sec.tree"
              :props="{ label: 'label', children: 'children' }"
              default-expand-all
              class="vault-tree"
            >
              <template #default="{ data }">
                <span class="tree-node">
                  <span>{{ data.label }}</span>
                  <el-link v-if="data.url" :href="data.url" target="_blank" type="primary" class="ml-2" :underline="false">
                    打开
                  </el-link>
                </span>
              </template>
            </el-tree>
            <el-empty v-else description="无书签数据" :image-size="64" />
          </template>

          <!-- 剪贴板开关 / 规则结果 -->
          <template v-else-if="sec.kind === 'clipboard_toggle'">
            <el-descriptions :column="1" border size="small" class="vault-kv">
              <el-descriptions-item
                v-for="([k, v], i) in objectEntries(sec.record)"
                :key="i"
                :label="k"
                label-class-name="vault-kv-label"
              >
                <pre v-if="isComplex(v)" class="json-pre-small inline-desc">{{ formatJson(v) }}</pre>
                <span v-else class="vault-primitive">{{ primitiveStr(v) }}</span>
              </el-descriptions-item>
            </el-descriptions>
          </template>

          <!-- 剪贴板日志 -->
          <template v-else-if="sec.kind === 'clipboard_log'">
            <div class="vault-inline-meta">
              <el-tag :type="sec.monitor ? 'success' : 'info'" size="small">
                监控 {{ sec.monitor ? '已开启' : '未开启' }}
              </el-tag>
              <el-tag v-if="sec.cleared" type="warning" size="small" class="ml-1">已清空缓冲</el-tag>
              <el-tag v-if="sec.count != null" size="small" class="ml-1">{{ sec.count }} 条事件</el-tag>
            </div>
            <template v-if="sec.rows.length">
              <el-table :data="pagedSlice(sec.id, sec.rows)" size="small" stripe max-height="320" class="mt-2">
                <el-table-column prop="type" label="类型" width="72" />
                <el-table-column label="时间" width="168">
                  <template #default="{ row }">{{ formatVaultTime(row.ts) }}</template>
                </el-table-column>
                <el-table-column prop="url" label="页面 URL" min-width="180" show-overflow-tooltip />
                <el-table-column label="内容摘要" min-width="220">
                  <template #default="{ row }">
                    <el-tooltip :content="String(row.content || '')" placement="top" :disabled="!row.content">
                      <span class="clip-preview">{{ clipPreview(row.content) }}</span>
                    </el-tooltip>
                  </template>
                </el-table-column>
              </el-table>
              <el-pagination
                v-if="needVaultPager(sec.rows)"
                v-model:current-page="pagerState(sec.id).page"
                v-model:page-size="pagerState(sec.id).size"
                :page-sizes="[30, 50, 100, 200]"
                :total="sec.rows.length"
                layout="total, sizes, prev, pager, next"
                small
                class="vault-pagebar mt-2"
                background
              />
            </template>
            <el-empty v-else description="暂无剪贴板事件" :image-size="64" />
          </template>

          <!-- 系统枚举 -->
          <template v-else-if="sec.kind === 'enumerate'">
            <template v-if="sec.pageContext != null">
              <el-descriptions :column="2" border size="small" class="vault-kv mb-2">
                <el-descriptions-item v-if="(sec.pageContext as any)?.hardware?.hardwareConcurrency" label="CPU 核心">{{ (sec.pageContext as any).hardware.hardwareConcurrency }}</el-descriptions-item>
                <el-descriptions-item v-if="(sec.pageContext as any)?.hardware?.deviceMemory" label="内存">{{ (sec.pageContext as any).hardware.deviceMemory }} GB</el-descriptions-item>
                <el-descriptions-item v-if="(sec.pageContext as any)?.screen" label="屏幕">{{ (sec.pageContext as any).screen.width }}×{{ (sec.pageContext as any).screen.height }} @{{ (sec.pageContext as any).screen.pixelRatio }}x</el-descriptions-item>
                <el-descriptions-item v-if="(sec.pageContext as any)?.hardware?.maxTouchPoints != null" label="触控点">{{ (sec.pageContext as any).hardware.maxTouchPoints }}</el-descriptions-item>
                <el-descriptions-item v-if="(sec.pageContext as any)?.gpu?.renderer" label="GPU" :span="2">{{ (sec.pageContext as any).gpu.renderer }}</el-descriptions-item>
                <el-descriptions-item v-if="(sec.pageContext as any)?.hardware?.connection" label="网络">{{ (sec.pageContext as any).hardware.connection.effectiveType }} / RTT {{ (sec.pageContext as any).hardware.connection.rtt }}ms</el-descriptions-item>
                <el-descriptions-item v-if="(sec.pageContext as any)?.page_url" label="采集页">{{ (sec.pageContext as any).page_url }}</el-descriptions-item>
              </el-descriptions>
              <el-collapse class="mt-2">
                <el-collapse-item title="完整 JSON" name="ctx">
                  <pre class="json-pre-small">{{ formatJson(sec.pageContext) }}</pre>
                </el-collapse-item>
              </el-collapse>
            </template>
            <el-text v-else type="info" size="small">无可用标签页上下文。</el-text>

            <template v-if="sec.extensions.length">
              <h5 class="vault-subtitle mt-3">检测到的扩展</h5>
              <el-table :data="pagedSlice(sec.id + ':ext', sec.extensions)" size="small" stripe max-height="200">
                <el-table-column prop="id" label="扩展 ID" min-width="200" show-overflow-tooltip />
                <el-table-column prop="name" label="名称" min-width="140" show-overflow-tooltip />
                <el-table-column prop="version" label="版本" width="100" show-overflow-tooltip />
              </el-table>
            </template>
          </template>

          <!-- DOM -->
          <template v-else-if="sec.kind === 'dom_snapshot'">
            <el-descriptions :column="1" border size="small" class="vault-kv mb-2">
              <el-descriptions-item label="标题">{{ sec.pageTitle || '—' }}</el-descriptions-item>
              <el-descriptions-item label="URL">
                <span class="break-all">{{ sec.url || '—' }}</span>
              </el-descriptions-item>
              <el-descriptions-item label="抓取时间">{{ formatVaultTime(sec.timestamp) }}</el-descriptions-item>
              <el-descriptions-item label="HTML 长度">
                <el-tag size="small">{{ sec.htmlLen }} 字符</el-tag>
              </el-descriptions-item>
            </el-descriptions>
            <el-collapse>
              <el-collapse-item title="HTML 预览" name="p">
                <pre class="json-pre-small">{{ sec.htmlPreview }}</pre>
              </el-collapse-item>
              <el-collapse-item title="完整 HTML" name="f">
                <pre class="json-pre-small">{{ sec.htmlFull }}</pre>
              </el-collapse-item>
            </el-collapse>
          </template>

          <!-- 标签页 -->
          <template v-else-if="sec.kind === 'tabs'">
            <el-table :data="pagedSlice(sec.id, sec.rows)" size="small" stripe max-height="360">
              <el-table-column prop="id" label="ID" width="72" align="center" />
              <el-table-column label="活动" width="80" align="center">
                <template #default="{ row }">
                  <el-tag v-if="row.active" type="success" size="small">当前</el-tag>
                  <span v-else class="sub">—</span>
                </template>
              </el-table-column>
              <el-table-column prop="title" label="标题" min-width="160" show-overflow-tooltip />
              <el-table-column prop="url" label="URL" min-width="220" show-overflow-tooltip />
              <el-table-column prop="windowId" label="窗口" width="80" align="center" />
            </el-table>
            <el-pagination
              v-if="needVaultPager(sec.rows)"
              v-model:current-page="pagerState(sec.id).page"
              v-model:page-size="pagerState(sec.id).size"
              :page-sizes="[30, 50, 100, 200]"
              :total="sec.rows.length"
              layout="total, sizes, prev, pager, next"
              small
              class="vault-pagebar mt-2"
              background
            />
          </template>

          <!-- 导航 -->
          <template v-else-if="sec.kind === 'navigate'">
            <el-result
              :icon="sec.record.success === false ? 'error' : 'success'"
              :title="sec.record.success === false ? '导航失败' : '导航已触发'"
              :sub-title="navigateSubtitle(sec.record)"
            />
            <pre v-if="sec.record.error" class="json-pre-small mt-2">{{ String(sec.record.error) }}</pre>
          </template>

          <!-- 简单成功 -->
          <template v-else-if="sec.kind === 'simple_ok'">
            <el-descriptions :column="1" border size="small" class="vault-kv">
              <el-descriptions-item
                v-for="([k, v], i) in objectEntries(sec.record)"
                :key="i"
                :label="k"
                label-class-name="vault-kv-label"
              >
                <span class="vault-primitive">{{ primitiveStr(v) }}</span>
              </el-descriptions-item>
            </el-descriptions>
          </template>

          <!-- 截图元信息（大图在顶部） -->
          <template v-else-if="sec.kind === 'screenshot_meta'">
            <el-descriptions :column="1" border size="small" class="vault-kv">
              <el-descriptions-item label="说明">{{ sec.note || '—' }}</el-descriptions-item>
              <el-descriptions-item label="页面 URL">
                <span class="break-all">{{ sec.url || '—' }}</span>
              </el-descriptions-item>
              <el-descriptions-item label="Tab ID">{{ sec.tab_id ?? '—' }}</el-descriptions-item>
              <el-descriptions-item label="时间">{{ formatVaultTime(sec.timestamp) }}</el-descriptions-item>
            </el-descriptions>
          </template>

          <!-- HTTP -->
          <template v-else-if="sec.kind === 'http'">
            <el-alert
              :type="sec.http.ok ? 'success' : 'error'"
              :title="sec.http.ok ? '请求完成' : '请求失败'"
              :closable="false"
              show-icon
              class="mb-2"
            >
              <template v-if="sec.http.error" #default>{{ sec.http.error }}</template>
            </el-alert>
            <div v-if="sec.http.status != null" class="vault-inline-meta mb-2">
              <el-tag type="primary" size="small">HTTP {{ sec.http.status }}</el-tag>
              <span v-if="sec.http.statusText" class="ml-2 sub">{{ sec.http.statusText }}</span>
            </div>
            <el-collapse>
              <el-collapse-item title="响应头" name="h">
                <el-table v-if="sec.http.headerRows.length" :data="sec.http.headerRows" size="small" stripe max-height="240">
                  <el-table-column prop="key" label="头" min-width="160" show-overflow-tooltip />
                  <el-table-column prop="value" label="值" min-width="260" show-overflow-tooltip />
                </el-table>
                <el-empty v-else description="无响应头" :image-size="48" />
              </el-collapse-item>
              <el-collapse-item :title="`响应体（${sec.http.bodyLen} 字符）`" name="b">
                <pre class="json-pre-small">{{ sec.http.bodyPreview }}</pre>
              </el-collapse-item>
            </el-collapse>
          </template>

          <!-- 下载 -->
          <template v-else-if="sec.kind === 'downloads'">
            <div class="vault-inline-meta">
              <el-tag size="small">{{ sec.count }} 条</el-tag>
              <el-tag v-if="sec.total != null" type="info" size="small" class="ml-1">总计 {{ sec.total }}</el-tag>
            </div>
            <el-alert v-if="sec.error" type="warning" :title="sec.error" class="mt-2" :closable="false" />
            <template v-if="sec.rows.length">
              <el-table :data="pagedSlice(sec.id, sec.rows)" size="small" stripe max-height="320" class="mt-2">
                <el-table-column prop="filename" label="文件" min-width="160" show-overflow-tooltip />
                <el-table-column prop="url" label="URL" min-width="200" show-overflow-tooltip />
                <el-table-column prop="state" label="状态" width="100" />
                <el-table-column prop="mime" label="MIME" width="120" show-overflow-tooltip />
              </el-table>
              <el-pagination
                v-if="needVaultPager(sec.rows)"
                v-model:current-page="pagerState(sec.id).page"
                v-model:page-size="pagerState(sec.id).size"
                :page-sizes="[30, 50, 100, 200]"
                :total="sec.rows.length"
                layout="total, sizes, prev, pager, next"
                small
                class="vault-pagebar mt-2"
                background
              />
            </template>
            <el-empty v-else description="无下载记录" :image-size="64" />
          </template>

          <!-- 存储 -->
          <template v-else-if="sec.kind === 'storage'">
            <el-collapse>
              <el-collapse-item v-if="sec.record.localStorage != null" title="localStorage" name="l">
                <pre class="json-pre-small">{{ formatJson(sec.record.localStorage) }}</pre>
              </el-collapse-item>
              <el-collapse-item v-if="sec.record.sessionStorage != null" title="sessionStorage" name="s">
                <pre class="json-pre-small">{{ formatJson(sec.record.sessionStorage) }}</pre>
              </el-collapse-item>
              <el-collapse-item v-if="sec.record.error" title="错误" name="e">
                <pre class="json-pre-small">{{ String(sec.record.error) }}</pre>
              </el-collapse-item>
            </el-collapse>
          </template>

          <!-- 表单采集 -->
          <template v-else-if="sec.kind === 'form_capture'">
            <div class="vault-inline-meta">
              <el-tag size="small">共 {{ sec.count }} 条</el-tag>
              <el-tag v-if="sec.cleared" type="warning" size="small" class="ml-1">已清空缓冲</el-tag>
            </div>
            <template v-if="sec.entries.length">
              <el-table :data="sec.entries" size="small" stripe max-height="400" class="mt-2">
                <el-table-column label="时间" width="168">
                  <template #default="{ row }">{{ formatVaultTime(row.ts) }}</template>
                </el-table-column>
                <el-table-column label="页面" min-width="200" show-overflow-tooltip>
                  <template #default="{ row }">{{ row.u || '—' }}</template>
                </el-table-column>
                <el-table-column label="字段" min-width="300">
                  <template #default="{ row }">
                    <div v-for="(field, fi) in (row.f || [])" :key="fi" class="form-field-row">
                      <el-tag size="small" :type="field.t === 'password' ? 'danger' : 'info'" effect="plain">{{ field.n || field.t }}</el-tag>
                      <code class="form-field-val">{{ field.v }}</code>
                    </div>
                  </template>
                </el-table-column>
              </el-table>
            </template>
            <el-empty v-else description="暂无采集到的表单" :image-size="48" />
          </template>

          <!-- 键盘记录 / 注入 / 自更新 -->
          <template v-else-if="sec.kind === 'keylogger' || sec.kind === 'inject_script' || sec.kind === 'self_action'">
            <el-descriptions :column="1" border size="small" class="vault-kv">
              <el-descriptions-item
                v-for="([k, v], i) in objectEntries(sec.record)"
                :key="i"
                :label="k"
                label-class-name="vault-kv-label"
              >
                <pre v-if="isComplex(v)" class="json-pre-small inline-desc">{{ formatJson(v) }}</pre>
                <span v-else class="vault-primitive">{{ primitiveStr(v) }}</span>
              </el-descriptions-item>
            </el-descriptions>
          </template>

          <!-- 网络日志 -->
          <template v-else-if="sec.kind === 'network_logs'">
            <el-tag size="small" class="mb-2">{{ sec.count }} 条</el-tag>
            <el-alert v-if="sec.error" type="warning" :title="sec.error" class="mb-2" :closable="false" />
            <el-table v-if="sec.rows.length" :data="pagedSlice(sec.id, sec.rows)" size="small" stripe max-height="320">
              <el-table-column prop="name" label="资源" min-width="220" show-overflow-tooltip />
              <el-table-column prop="type" label="类型" width="100" show-overflow-tooltip />
              <el-table-column prop="duration" label="耗时(ms)" width="110" align="right" />
              <el-table-column prop="size" label="体积" width="88" align="right" />
            </el-table>
            <el-pagination
              v-if="sec.rows.length && needVaultPager(sec.rows)"
              v-model:current-page="pagerState(sec.id).page"
              v-model:page-size="pagerState(sec.id).size"
              :page-sizes="[30, 50, 100, 200]"
              :total="sec.rows.length"
              layout="total, sizes, prev, pager, next"
              small
              class="vault-pagebar mt-2"
              background
            />
            <pre v-else class="json-pre-small">{{ formatJson(sec) }}</pre>
          </template>

          <!-- 扩展列表 -->
          <template v-else-if="sec.kind === 'extensions_list'">
            <div class="vault-inline-meta">
              <el-tag size="small">本表 {{ sec.count }} 个</el-tag>
              <el-tag v-if="sec.total != null" type="info" size="small" class="ml-1">安装总数 {{ sec.total }}</el-tag>
              <el-tag v-if="sec.enabledOnly" type="success" size="small" class="ml-1">仅已启用</el-tag>
            </div>
            <el-table :data="pagedSlice(sec.id, sec.rows)" size="small" stripe max-height="380" class="mt-2">
              <el-table-column prop="name" label="名称" min-width="140" show-overflow-tooltip />
              <el-table-column prop="version" label="版本" width="100" show-overflow-tooltip />
              <el-table-column label="启用" width="72" align="center">
                <template #default="{ row }">
                  <el-tag :type="row.enabled ? 'success' : 'info'" size="small">{{ row.enabled ? '是' : '否' }}</el-tag>
                </template>
              </el-table-column>
              <el-table-column prop="type" label="类型" width="100" show-overflow-tooltip />
              <el-table-column prop="install_type" label="安装来源" width="120" show-overflow-tooltip />
              <el-table-column label="权限" min-width="200">
                <template #default="{ row }">
                  <el-tooltip
                    :content="(row.permissions || []).join(', ') || '—'"
                    placement="top"
                    :disabled="!(row.permissions && row.permissions.length)"
                  >
                    <span class="perm-ellipsis">{{ (row.permissions || []).slice(0, 3).join(', ') || '—' }}</span>
                  </el-tooltip>
                </template>
              </el-table-column>
            </el-table>
            <el-pagination
              v-if="needVaultPager(sec.rows)"
              v-model:current-page="pagerState(sec.id).page"
              v-model:page-size="pagerState(sec.id).size"
              :page-sizes="[30, 50, 100, 200]"
              :total="sec.rows.length"
              layout="total, sizes, prev, pager, next"
              small
              class="vault-pagebar mt-2"
              background
            />
          </template>

          <!-- 原始值 -->
          <template v-else-if="sec.kind === 'primitive'">
            <pre class="json-pre-small">{{ primitiveStr(sec.value) }}</pre>
          </template>

          <!-- 兜底 JSON -->
          <template v-else-if="sec.kind === 'json_fallback'">
            <pre class="json-pre-small">{{ formatJson(sec.data) }}</pre>
          </template>
        </div>
      </div>

      <el-collapse v-if="vaultRawJson" class="vault-raw-collapse">
        <el-collapse-item title="原始 JSON 数据" name="raw">
          <pre class="json-pre">{{ vaultRawJson }}</pre>
        </el-collapse-item>
      </el-collapse>
    </el-dialog>
  </div>
</template>

<script setup lang="ts">
import { ref, computed, onMounted, watch, reactive } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { Refresh } from '@element-plus/icons-vue'
import { ElMessage } from 'element-plus'
import { agentApi } from '../api/agent'
import { vaultExportUrl } from '../api/proxy'
import type { AgentInfo, TaskInfo, VaultEntry } from '../types'
import { formatAgentDropdownOneLine } from '../utils/agentSelectLabel'
import { resolveAgentCode } from '../utils/lexicon'
import { buildVaultViewModel, formatVaultTime, type VaultSection } from '../utils/vaultResultView'
import { copyTextToClipboard } from '../utils/copyText'

const route = useRoute()
const router = useRouter()

const agentId = ref((route.query.agent_id as string) || '')
const options = ref<AgentInfo[]>([])
const lookupLoading = ref(false)
const busy = ref(false)
const taskStatusFilter = ref('')
const taskSearch = ref('')
const page = ref(1)
const pageSize = ref(20)
const total = ref(0)
const taskRows = ref<TaskInfo[]>([])
const vaultRows = ref<VaultEntry[]>([])
const exporting = ref(false)

const payloadDlg = ref(false)
const payloadJson = ref('')
const vaultDlg = ref(false)
const vaultJson = ref('')
const vaultImageUrl = ref('')
const vaultImageMeta = ref<{ url?: string; tab_id?: number; timestamp?: number } | null>(null)
const vaultSections = ref<VaultSection[]>([])
const vaultRawJson = ref('')

/** 回传弹窗内大表分页，避免数千行 Cookies 等一次渲染卡死 */
const VAULT_TABLE_THRESHOLD = 40
const vaultTablePager = reactive<Record<string, { page: number; size: number }>>({})

function pagerState(id: string) {
  if (!vaultTablePager[id]) vaultTablePager[id] = { page: 1, size: 50 }
  return vaultTablePager[id]
}

function pagedSlice<T>(id: string, rows: T[] | undefined): T[] {
  const r = rows ?? []
  const p = pagerState(id)
  const start = (p.page - 1) * p.size
  return r.slice(start, start + p.size)
}

function needVaultPager(rows: unknown[] | undefined) {
  return (rows?.length ?? 0) > VAULT_TABLE_THRESHOLD
}

function resetVaultTablePager() {
  for (const k of Object.keys(vaultTablePager)) delete vaultTablePager[k]
}

/** 与详情页「下发任务」选项一致，供 plan._meta.sa 与旧 action 字符串使用 */
const TASK_ACTION_CN: Record<string, string> = {
  plan: '任务计划',
  get_cookies: '获取 Cookies',
  get_request_headers: '获取请求头',
  get_cached_credentials: '获取缓存凭据',
  execute_js: '执行 JavaScript',
  fetch_proxy: '获取代理信息',
  get_history: '浏览历史',
  get_bookmarks: '书签导出',
  enable_clipboard_monitor: '启用剪贴板监控',
  disable_clipboard_monitor: '禁用剪贴板监控',
  set_clipboard_replace: '设置剪贴板替换规则',
  get_clipboard_log: '拉取剪贴板日志',
  enumerate_system: '系统信息枚举',
  get_dom_snapshot: 'DOM 快照',
  get_tabs: '列出所有标签页',
  navigate: '页面导航',
  screenshot: '可见区域截图',
  http_request: 'HTTP 请求 (Tab 上下文)',
  get_extensions: '获取浏览器拓展信息',
  self_stop: '远程停用',
  self_uninstall: '远程卸除扩展',
  self_update: '远程更新扩展',
}

const STATUS_CN: Record<string, string> = {
  pending: '待处理',
  processing: '执行中',
  completed: '已完成',
  failed: '失败',
}

/** 每个 task_id 保留最近一条回传 */
const vaultByTaskId = computed(() => {
  const m = new Map<string, VaultEntry>()
  for (const v of vaultRows.value) {
    const tid = v.task_id
    if (!tid) continue
    const prev = m.get(tid)
    if (!prev || (v.collected_at || 0) >= (prev.collected_at || 0)) m.set(tid, v)
  }
  return m
})

const currentAgent = computed(() => options.value.find((a) => a.agent_id === agentId.value) ?? null)

function shortTaskId(id: string, head = 10, tail = 6): string {
  const s = String(id || '')
  if (s.length <= head + tail + 1) return s
  return `${s.slice(0, head)}…${s.slice(-tail)}`
}

function taskActionLabel(row: TaskInfo): string {
  const p = row.payload || {}
  const sa = p._meta?.sa
  if (typeof sa === 'string' && TASK_ACTION_CN[sa]) return TASK_ACTION_CN[sa]
  if (typeof sa === 'string') return sa
  const a = row.action
  if (typeof a === 'string' && TASK_ACTION_CN[a]) return TASK_ACTION_CN[a]
  return typeof a === 'string' ? a : '—'
}

function statusLabel(s: string): string {
  return STATUS_CN[s] || s || '—'
}

function statusTagType(s: string): 'success' | 'danger' | 'warning' | 'info' {
  if (s === 'completed') return 'success'
  if (s === 'failed') return 'danger'
  if (s === 'processing') return 'warning'
  return 'info'
}

function formatAgentCell(row: TaskInfo): string {
  const aid = row.agent_id || agentId.value
  const a = aid === currentAgent.value?.agent_id ? currentAgent.value : options.value.find((x) => x.agent_id === aid)
  if (!a) return aid ? `ID ${shortTaskId(aid, 8, 4)}` : '—'
  const parts: string[] = []
  if (a.seq != null) parts.push(`#${a.seq}`)
  if (a.ip) parts.push(a.ip)
  if (a.remark) parts.push(String(a.remark).slice(0, 24) + (String(a.remark).length > 24 ? '…' : ''))
  return parts.length ? parts.join(' · ') : a.agent_id
}

function formatTime(ts: number) {
  return new Date(ts * 1000).toLocaleString('zh-CN')
}

function formatJson(v: unknown): string {
  try {
    return JSON.stringify(v, null, 2)
  } catch {
    return String(v)
  }
}

function objectEntries(obj: Record<string, unknown>): [string, unknown][] {
  return Object.entries(obj || {})
}

function isComplex(v: unknown): boolean {
  return v !== null && typeof v === 'object'
}

function primitiveStr(v: unknown): string {
  if (v == null) return '—'
  if (typeof v === 'string' || typeof v === 'number' || typeof v === 'boolean') return String(v)
  return formatJson(v)
}

function clipPreview(s: unknown, max = 120): string {
  const t = String(s ?? '')
  if (!t.length) return '—'
  if (t.length <= max) return t
  return `${t.slice(0, max)}…`
}

function navigateSubtitle(r: Record<string, unknown>): string {
  const parts: string[] = []
  if (r.message != null && String(r.message).length) parts.push(String(r.message))
  if (r.tab_id != null) parts.push(`Tab ${r.tab_id}`)
  if (r.created_tab === true) parts.push('已新建标签页')
  return parts.join(' · ') || '已完成'
}

function prettyHeaderSource(src: string | undefined): string {
  const s = String(src || '').trim().toLowerCase()
  if (!s) return '—'
  if (s === 'captured_auth_like') return '真实请求鉴权头'
  if (s === 'captured') return '真实请求头'
  if (s === 'content_hook_auth_like') return '页面主世界鉴权头'
  if (s === 'content_hook') return '页面主世界请求头'
  if (s === 'storage_fallback') return '页面存储兜底'
  if (s === 'none') return '未命中'
  return src || '—'
}

function openPayload(row: TaskInfo) {
  try {
    payloadJson.value = JSON.stringify(row.payload ?? {}, null, 2)
  } catch {
    payloadJson.value = String(row.payload)
  }
  payloadDlg.value = true
}

function openVault(row: VaultEntry) {
  resetVaultTablePager()
  const d = row.data
  const vm = buildVaultViewModel(d)

  vaultImageUrl.value = vm.imageUrl
  vaultImageMeta.value = vm.imageMeta
  vaultSections.value = vm.sections
  vaultRawJson.value = vm.rawJson
  
  let hint = ''
  if (d && typeof d === 'object' && !Array.isArray(d)) {
    const c = (d as Record<string, unknown>).c
    if (typeof c === 'string' && c.trim()) {
      const human = resolveAgentCode(c.trim())
      hint =
        human !== c.trim()
          ? `短码 ${c.trim()}：${human}\n\n`
          : `短码 ${c.trim()}（若需中文说明请刷新页面以同步词表）\n\n`
    }
  }
  vaultJson.value = hint + vm.rawJson
  vaultDlg.value = true
}

async function copyVaultJson() {
  if (!vaultJson.value) return
  const ok = await copyTextToClipboard(vaultJson.value)
  if (ok) ElMessage.success('已复制到剪贴板')
  else ElMessage.warning('复制失败，请手动选择文本复制')
}

async function copyPayloadJson() {
  if (!payloadJson.value) return
  const ok = await copyTextToClipboard(payloadJson.value)
  if (ok) ElMessage.success('已复制到剪贴板')
  else ElMessage.warning('复制失败，请手动选择文本复制')
}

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

async function ensureCurrentAgentInOptions() {
  if (!agentId.value) return
  if (options.value.some((a) => a.agent_id === agentId.value)) return
  try {
    const one = await agentApi.getAgentOne(agentId.value)
    options.value = [one, ...options.value.filter((a) => a.agent_id !== one.agent_id)]
  } catch {
    /* ignore */
  }
}

async function loadData() {
  if (!agentId.value) return
  busy.value = true
  try {
    const status = taskStatusFilter.value === '' 
      ? undefined 
      : (taskStatusFilter.value as 'pending' | 'processing' | 'completed' | 'failed')
    const q = taskSearch.value.trim()
    const [taskPage, vaultPage] = await Promise.all([
      agentApi.getAgentTasksPage(agentId.value, {
        page: page.value,
        page_size: pageSize.value,
        status,
        q,
      }),
      agentApi.getAgentVaultPage(agentId.value, {
        page: 1,
        page_size: 200,
        q,
      }),
    ])
    taskRows.value = taskPage.items || []
    total.value = Number(taskPage.total || 0)
    page.value = Number(taskPage.page || page.value)
    pageSize.value = Number(taskPage.page_size || pageSize.value)
    vaultRows.value = vaultPage.items || []
    await ensureCurrentAgentInOptions()
  } finally {
    busy.value = false
  }
}

async function onSizeChange() {
  page.value = 1
  await loadData()
}

async function reload() {
  if (!agentId.value) {
    ElMessage.warning('请先选择终端')
    return
  }
  await loadData()
  ElMessage.success('已刷新')
}

function syncQuery() {
  router.replace({
    query: {
      ...route.query,
      agent_id: agentId.value || undefined,
    },
  })
}

function onAgentChange() {
  taskStatusFilter.value = ''
  taskSearch.value = ''
  page.value = 1
  loadData()
  syncQuery()
}

async function exportVault() {
  if (!agentId.value) return
  exporting.value = true
  try {
    const token = localStorage.getItem('webstrike_access_token') || ''
    const url = vaultExportUrl(agentId.value)
    const res = await fetch(url, {
      headers: token ? { Authorization: `Bearer ${token}` } : {},
    })
    if (!res.ok) {
      ElMessage.error(`导出失败: ${res.status}`)
      return
    }
    const blob = await res.blob()
    const a = document.createElement('a')
    a.href = URL.createObjectURL(blob)
    a.download = `vault-${agentId.value}.json`
    a.click()
    URL.revokeObjectURL(a.href)
    ElMessage.success('已开始下载')
  } catch {
    ElMessage.error('导出失败')
  } finally {
    exporting.value = false
  }
}

watch(
  () => route.query.agent_id,
  (q) => {
    const s = typeof q === 'string' ? q : ''
    if (s && s !== agentId.value) {
      agentId.value = s
      loadData()
    }
  },
)

watch([taskStatusFilter, taskSearch], () => {
  if (!agentId.value) return
  page.value = 1
  void loadData()
})

onMounted(async () => {
  await runLookup('')
  if (agentId.value) {
    await ensureCurrentAgentInOptions()
    await loadData()
  }
})
</script>

<style scoped>
.page-enterprise {
  max-width: 1200px;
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
.page-head__main p {
  margin: 8px 0 0;
  color: #64748b;
  font-size: 0.9rem;
}
.panel {
  border-radius: 12px;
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
.picker-row .agent-picker-wide {
  flex: 1;
  min-width: 320px;
}
.sub {
  color: #94a3b8;
  font-size: 12px;
}
.mt {
  margin-top: 12px;
}
.filters-bar {
  display: flex;
  align-items: center;
  gap: 12px;
  flex-wrap: wrap;
  margin-top: 6px;
  padding: 10px 12px;
  background: #f8fafc;
  border: 1px solid #e2e8f0;
  border-radius: 10px;
}
.mono {
  font-family: ui-monospace, monospace;
  font-size: 12px;
}
.id-trunc {
  cursor: default;
  color: #334155;
}
.json-pre {
  max-height: 60vh;
  overflow: auto;
  font-size: 12px;
  background: #f8fafc;
  padding: 12px;
  border-radius: 8px;
  line-height: 1.5;
  white-space: pre-wrap;
  word-break: break-word;
}

.vault-image-section {
  margin-bottom: 20px;
}

.vault-image-preview-wrap {
  min-height: 220px;
  background: #f8fafc;
  border-radius: 10px;
  border: 1px solid #e2e8f0;
  display: flex;
  align-items: center;
  justify-content: center;
  overflow: hidden;
}

.vault-image-preview {
  max-width: 100%;
  max-height: 440px;
  object-fit: contain;
}

.vault-image-meta {
  margin-top: 8px;
  padding: 8px;
  background: #f8fafc;
  border-radius: 6px;
}

.meta-line {
  font-size: 12px;
  color: #64748b;
  margin-top: 4px;
  word-break: break-all;
}

.vault-formatted-section {
  margin-bottom: 16px;
}

.vault-section {
  margin-bottom: 16px;
  padding: 12px;
  background: #f8fafc;
  border-radius: 8px;
  border: 1px solid #e2e8f0;
}

.vault-section-title {
  margin: 0 0 12px 0;
  font-size: 14px;
  font-weight: 600;
  color: #334155;
}

.vault-kv :deep(.el-descriptions__label.vault-kv-label) {
  width: 180px;
  color: #475569;
}

.vault-primitive {
  white-space: pre-wrap;
  word-break: break-word;
}

.vault-raw-collapse {
  margin-top: 16px;
}

.vault-raw-collapse :deep(.el-collapse-item__header) {
  font-size: 13px;
  color: #64748b;
}

.json-pre-small {
  max-height: 300px;
  overflow: auto;
  font-size: 12px;
  background: #fff;
  padding: 10px;
  border-radius: 6px;
  border: 1px solid #e2e8f0;
  line-height: 1.5;
  white-space: pre-wrap;
  word-break: break-word;
}
.agent-picker-wide {
  min-width: 320px;
}
.table-pager {
  display: flex;
  justify-content: flex-end;
  margin-top: 10px;
}

.vault-pagebar {
  justify-content: flex-end;
}

.vault-inline-meta {
  display: flex;
  align-items: center;
  flex-wrap: wrap;
  gap: 6px;
}
.vault-subtitle {
  margin: 0 0 8px;
  font-size: 13px;
  font-weight: 600;
  color: #475569;
}
.tree-node {
  display: inline-flex;
  align-items: center;
  flex-wrap: wrap;
}
.form-field-row {
  display: flex;
  align-items: center;
  gap: 6px;
  margin-bottom: 2px;
}
.form-field-val {
  font-size: 12px;
  color: #0f172a;
  word-break: break-all;
}
.clip-preview {
  display: inline-block;
  max-width: 100%;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
  font-size: 12px;
  color: #334155;
}
.perm-ellipsis {
  font-size: 12px;
  color: #64748b;
  display: inline-block;
  max-width: 100%;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}
.sub-line {
  font-size: 12px;
  color: #64748b;
  margin-top: 2px;
}
.break-all {
  word-break: break-all;
}
.text-danger {
  color: #dc2626;
  font-size: 13px;
}
.sub {
  font-size: 12px;
  color: #94a3b8;
}
.inline-desc {
  margin: 0;
  max-height: 200px;
}
.mt-2 {
  margin-top: 8px;
}
.mb-2 {
  margin-bottom: 8px;
}
.mt-3 {
  margin-top: 12px;
}
.ml-1 {
  margin-left: 4px;
}
.ml-2 {
  margin-left: 8px;
}
.vault-tree {
  background: #fff;
  border: 1px solid #e2e8f0;
  border-radius: 8px;
  padding: 8px;
}
</style>
