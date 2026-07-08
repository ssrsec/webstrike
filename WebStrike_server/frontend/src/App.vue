<template>
  <div v-if="isPublic" class="public-shell">
    <router-view />
  </div>
  <el-container v-else class="layout-root">
    <el-aside :width="asideWidth" class="aside">
      <div class="brand">
        <span class="brand-mark">
          <span class="brand-glyph">W</span>
        </span>
        <div class="brand-text">
          <span class="brand-title">WebStrike</span>
          <span class="brand-sub">Console</span>
        </div>
      </div>
      <el-menu
        :default-active="activeMenu"
        :default-openeds="['control-host']"
        router
        class="side-menu"
        :collapse="collapsed"
        background-color="transparent"
        text-color="#cbd5e1"
        active-text-color="#38bdf8"
      >
        <el-menu-item index="/">
          <el-icon><Odometer /></el-icon>
          <span>仪表盘</span>
        </el-menu-item>
        <el-menu-item index="/agents">
          <el-icon><List /></el-icon>
          <span>Agent 列表</span>
        </el-menu-item>
        <el-sub-menu index="control-host">
          <template #title>
            <el-icon><Cpu /></el-icon>
            <span>主机控制</span>
          </template>
          <el-menu-item index="/control/realtime">
            <el-icon><VideoCamera /></el-icon>
            <span>实时控制</span>
          </el-menu-item>
          <el-menu-item index="/control/cookie-takeover">
            <el-icon><Key /></el-icon>
            <span>权限接管</span>
          </el-menu-item>
          <el-menu-item index="/control/task-dispatch">
            <el-icon><EditPen /></el-icon>
            <span>任务下发</span>
          </el-menu-item>
          <el-menu-item index="/agent-data">
            <el-icon><FolderOpened /></el-icon>
            <span>任务结果</span>
          </el-menu-item>
        </el-sub-menu>
        <el-menu-item index="/extension-templates">
          <el-icon><Folder /></el-icon>
          <span>扩展模板</span>
        </el-menu-item>
        <el-menu-item index="/generator">
          <el-icon><Download /></el-icon>
          <span>生成 Agent</span>
        </el-menu-item>
        <el-menu-item index="/audit-logs">
          <el-icon><Document /></el-icon>
          <span>日志审计</span>
        </el-menu-item>
        <el-menu-item index="/settings">
          <el-icon><Setting /></el-icon>
          <span>系统设置</span>
        </el-menu-item>
      </el-menu>
      <div class="aside-foot">
        <el-button text class="collapse-btn" @click="collapsed = !collapsed">
          {{ collapsed ? '展开' : '收起' }}
        </el-button>
      </div>
    </el-aside>
    <el-container class="main-col">
      <el-header class="top-bar" height="56px">
        <div class="top-bar-inner">
          <span />
          <div class="top-actions">
            <el-dropdown trigger="click" @command="onUserCommand">
              <span class="user-pill">
                <el-icon><User /></el-icon>
                {{ displayName }}
                <el-icon class="caret"><ArrowDown /></el-icon>
              </span>
              <template #dropdown>
                <el-dropdown-menu>
                  <el-dropdown-item command="settings">系统设置</el-dropdown-item>
                  <el-dropdown-item command="change-password">修改密码</el-dropdown-item>
                  <el-dropdown-item divided command="logout">退出登录</el-dropdown-item>
                </el-dropdown-menu>
              </template>
            </el-dropdown>
          </div>
        </div>
      </el-header>
      <el-main class="content-main">
        <router-view v-slot="{ Component }">
          <transition name="fade" mode="out-in">
            <component :is="Component" />
          </transition>
        </router-view>
      </el-main>
    </el-container>

    <el-dialog
      v-model="pwdDialogVisible"
      title="修改密码"
      width="420px"
      destroy-on-close
      @closed="resetPwdForm"
    >
      <el-form class="pwd-dialog-form" label-position="top" @submit.prevent="submitChangePassword">
        <el-form-item label="当前密码">
          <el-input
            v-model="pwdForm.current"
            type="password"
            show-password
            autocomplete="current-password"
          />
        </el-form-item>
        <el-form-item label="新密码（至少 8 位）">
          <el-input
            v-model="pwdForm.new1"
            type="password"
            show-password
            autocomplete="new-password"
          />
        </el-form-item>
        <el-form-item label="确认新密码">
          <el-input
            v-model="pwdForm.new2"
            type="password"
            show-password
            autocomplete="new-password"
          />
        </el-form-item>
        <div class="pwd-dialog-actions">
          <el-button @click="pwdDialogVisible = false">取消</el-button>
          <el-button type="primary" :loading="pwdLoading" native-type="submit">更新密码</el-button>
        </div>
      </el-form>
    </el-dialog>
  </el-container>
</template>

<script setup lang="ts">
import { computed, reactive, ref, onMounted, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { ElMessage } from 'element-plus'
import {
  Odometer,
  List,
  VideoCamera,
  Cpu,
  Key,
  EditPen,
  FolderOpened,
  Folder,
  Download,
  Setting,
  Document,
  User,
  ArrowDown,
} from '@element-plus/icons-vue'
import { useAuthStore } from './store/authStore'
import { useSiteStore } from './store/siteStore'
import { authApi } from './api/auth'
import { ensureLexicon } from './utils/lexicon'

const route = useRoute()
const router = useRouter()
const auth = useAuthStore()
const site = useSiteStore()

const collapsed = ref(false)
const displayName = ref('管理员')

const pwdDialogVisible = ref(false)
const pwdLoading = ref(false)
const pwdForm = reactive({
  current: '',
  new1: '',
  new2: '',
})

function resetPwdForm() {
  pwdForm.current = ''
  pwdForm.new1 = ''
  pwdForm.new2 = ''
}

async function submitChangePassword() {
  if (pwdForm.new1.length < 8) {
    ElMessage.warning('新密码至少 8 位')
    return
  }
  if (pwdForm.new1 !== pwdForm.new2) {
    ElMessage.warning('两次新密码不一致')
    return
  }
  pwdLoading.value = true
  try {
    await authApi.changePassword(pwdForm.current, pwdForm.new1)
    ElMessage.success('密码已更新，请重新登录')
    pwdDialogVisible.value = false
    auth.logout()
    await router.replace(site.loginPath)
  } catch {
    /* 拦截器已提示 */
  } finally {
    pwdLoading.value = false
  }
}

const asideWidth = computed(() => (collapsed.value ? '72px' : '220px'))

/** 已登录时仍走控制台壳（含根路径仪表盘）；仅未登录的公开页（登录/伪装根）用无侧栏布局 */
const isPublic = computed(
  () => route.meta.public === true && !auth.accessToken,
)

const activeMenu = computed(() => {
  const p = route.path
  if (p.startsWith('/agents/')) return '/agents'
  if (p === '/agents') return '/agents'
  if (p.startsWith('/agent-data')) return '/agent-data'
  if (p.startsWith('/audit-logs')) return '/audit-logs'
  if (p.startsWith('/control/')) return p
  return p
})

async function refreshDisplayName() {
  if (!auth.accessToken) return
  try {
    const me = await authApi.me()
    displayName.value = me.username || '管理员'
  } catch {
    displayName.value = '管理员'
  }
}

onMounted(() => {
  void refreshDisplayName()
  void ensureLexicon()
})

watch(
  () => auth.accessToken,
  (t) => {
    if (t) void refreshDisplayName()
    else displayName.value = '管理员'
  },
)

async function onUserCommand(cmd: string) {
  if (cmd === 'settings') router.push('/settings')
  if (cmd === 'change-password') {
    resetPwdForm()
    pwdDialogVisible.value = true
  }
  if (cmd === 'logout') {
    try {
      if (auth.accessToken) await authApi.logout()
    } catch {
      /* 令牌已失效时仍执行本地登出 */
    }
    auth.logout()
    router.push(site.loginPath).catch(() => {})
  }
}
</script>

<style scoped>
.public-shell {
  min-height: 100vh;
}

.layout-root {
  min-height: 100vh;
  background: #f1f5f9;
}

.aside {
  background: linear-gradient(180deg, #0f172a 0%, #1e293b 100%);
  display: flex;
  flex-direction: column;
  border-right: 1px solid rgba(148, 163, 184, 0.12);
  transition: width 0.2s ease;
}

.brand {
  display: flex;
  align-items: center;
  gap: 10px;
  padding: 20px 16px;
  border-bottom: 1px solid rgba(148, 163, 184, 0.1);
}

.brand-mark {
  width: 36px;
  height: 36px;
  border-radius: 11px;
  background:
    radial-gradient(circle at 28% 28%, rgba(255, 255, 255, 0.35), transparent 44%),
    linear-gradient(138deg, #22d3ee 0%, #6366f1 56%, #8b5cf6 100%);
  flex-shrink: 0;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  box-shadow:
    0 8px 18px rgba(99, 102, 241, 0.32),
    inset 0 1px 0 rgba(255, 255, 255, 0.35);
}

.brand-glyph {
  color: #fff;
  font-size: 15px;
  font-weight: 800;
  letter-spacing: -0.02em;
  text-shadow: 0 2px 8px rgba(15, 23, 42, 0.35);
}

.brand-text {
  display: flex;
  flex-direction: column;
  line-height: 1.2;
  overflow: hidden;
}

.brand-title {
  font-weight: 700;
  font-size: 15px;
  color: #f8fafc;
  letter-spacing: -0.02em;
}

.brand-sub {
  font-size: 11px;
  color: #94a3b8;
  text-transform: uppercase;
  letter-spacing: 0.06em;
}

.side-menu {
  flex: 1;
  border-right: none !important;
  padding: 8px 6px;
}

.side-menu :deep(.el-menu-item) {
  border-radius: 8px;
  margin: 2px 0;
}

.side-menu :deep(.el-menu-item.is-active) {
  background: rgba(56, 189, 248, 0.12) !important;
}

.aside-foot {
  padding: 12px;
  border-top: 1px solid rgba(148, 163, 184, 0.1);
}

.collapse-btn {
  width: 100%;
  color: #94a3b8 !important;
  justify-content: center;
}

.main-col {
  flex-direction: column;
  min-width: 0;
}

.top-bar {
  background: #fff;
  border-bottom: 1px solid #e2e8f0;
  padding: 0;
  box-shadow: 0 1px 0 rgba(15, 23, 42, 0.04);
}

.top-bar-inner {
  height: 100%;
  display: flex;
  align-items: center;
  justify-content: space-between;
  padding: 0 24px;
}

.user-pill {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  padding: 6px 12px;
  border-radius: 999px;
  background: #f1f5f9;
  color: #334155;
  font-size: 13px;
  cursor: pointer;
}

.user-pill .caret {
  font-size: 12px;
  opacity: 0.7;
}

.content-main {
  padding: 18px 20px 28px;
  background: #f1f5f9;
  min-height: calc(100vh - 56px);
}

.fade-enter-active,
.fade-leave-active {
  transition: opacity 0.12s ease;
}
.fade-enter-from,
.fade-leave-to {
  opacity: 0;
}

.pwd-dialog-form :deep(.el-form-item) {
  margin-bottom: 16px;
}

.pwd-dialog-form :deep(.el-form-item__label) {
  font-weight: 600;
  color: #334155;
}

.pwd-dialog-actions {
  display: flex;
  justify-content: flex-end;
  gap: 10px;
  margin-top: 8px;
  padding-top: 4px;
}
</style>
