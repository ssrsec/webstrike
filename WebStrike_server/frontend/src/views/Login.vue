<template>
  <div class="login-page">
    <div class="login-bg" aria-hidden="true" />
    <div class="login-card-wrap">
      <el-card class="login-card" shadow="hover">
        <template #header>
          <div class="card-head">
            <span class="logo-dot">
              <span class="logo-glyph">W</span>
            </span>
            <div>
              <h1>WebStrike</h1>
              <p class="sub">控制台登录</p>
            </div>
          </div>
        </template>
        <el-form :model="form" @submit.prevent="submit" label-position="top">
          <el-form-item label="用户名">
            <el-input v-model="form.username" autocomplete="username" size="large" clearable />
          </el-form-item>
          <el-form-item label="密码">
            <el-input
              v-model="form.password"
              type="password"
              show-password
              autocomplete="current-password"
              size="large"
              @keyup.enter="submit"
            />
          </el-form-item>
          <el-button type="primary" size="large" class="submit-btn" :loading="loading" native-type="submit">
            登录
          </el-button>
        </el-form>
      </el-card>
    </div>
  </div>
</template>

<script setup lang="ts">
import { reactive, ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { ElMessage } from 'element-plus'
import { authApi } from '../api/auth'
import { fetchLoginCryptoParams } from '../api/publicConfig'
import { aesGcmEncryptUtf8Password } from '../utils/loginCrypto'
import { useAuthStore } from '../store/authStore'

const route = useRoute()
const router = useRouter()
const auth = useAuthStore()

const form = reactive({
  username: '',
  password: '',
})
const loading = ref(false)

function isAxiosErr(e: unknown): e is { isAxiosError?: boolean } {
  return typeof e === 'object' && e !== null && 'isAxiosError' in e
}

async function submit() {
  if (!form.username.trim() || !form.password) {
    ElMessage.warning('请输入用户名和密码')
    return
  }
  loading.value = true
  try {
    const cryptoParams = await fetchLoginCryptoParams()
    const enc = await aesGcmEncryptUtf8Password(cryptoParams.key_b64, form.password)
    const r = await authApi.login(form.username.trim(), cryptoParams.login_sid, enc)
    if (!r?.access_token) {
      ElMessage.error('登录响应异常，请重试')
      return
    }
    auth.setToken(r.access_token)
    form.password = ''
    const redir = typeof route.query.redirect === 'string' ? route.query.redirect : '/agents'
    await router.replace(redir.startsWith('/') ? redir : '/agents')
    ElMessage.success('登录成功')
  } catch (e) {
    if (isAxiosErr(e)) {
      /* 401/403 等由 axios 拦截器提示 */
      return
    }
    const msg = e instanceof Error ? e.message : String(e)
    ElMessage.error(msg || '登录失败，请重试')
  } finally {
    loading.value = false
  }
}
</script>

<style scoped>
.login-page {
  min-height: 100vh;
  display: flex;
  align-items: center;
  justify-content: center;
  position: relative;
  overflow: hidden;
  background: #0f1419;
}

.login-bg {
  position: absolute;
  inset: 0;
  background:
    radial-gradient(ellipse 80% 50% at 50% -20%, rgba(56, 189, 248, 0.25), transparent),
    radial-gradient(ellipse 60% 40% at 100% 100%, rgba(99, 102, 241, 0.2), transparent),
    linear-gradient(165deg, #0f1419 0%, #1a2332 100%);
}

.login-card-wrap {
  position: relative;
  z-index: 1;
  width: 100%;
  max-width: 420px;
  padding: 24px;
}

.login-card {
  border-radius: 16px;
  border: 1px solid rgba(255, 255, 255, 0.08);
  background: rgba(255, 255, 255, 0.98);
  backdrop-filter: blur(12px);
}

.card-head {
  display: flex;
  align-items: center;
  gap: 14px;
}

.logo-dot {
  width: 44px;
  height: 44px;
  border-radius: 14px;
  background:
    radial-gradient(circle at 28% 28%, rgba(255, 255, 255, 0.42), transparent 44%),
    linear-gradient(138deg, #22d3ee 0%, #6366f1 56%, #8b5cf6 100%);
  box-shadow:
    0 10px 24px rgba(79, 70, 229, 0.34),
    inset 0 1px 0 rgba(255, 255, 255, 0.45);
  display: inline-flex;
  align-items: center;
  justify-content: center;
  position: relative;
}

.logo-glyph {
  font-size: 18px;
  font-weight: 800;
  line-height: 1;
  color: #fff;
  letter-spacing: -0.02em;
  text-shadow: 0 2px 10px rgba(15, 23, 42, 0.35);
}

.card-head h1 {
  margin: 0;
  font-size: 1.35rem;
  font-weight: 700;
  color: #0f172a;
  letter-spacing: -0.02em;
}

.sub {
  margin: 4px 0 0;
  font-size: 0.875rem;
  color: #64748b;
}

.submit-btn {
  width: 100%;
  margin-top: 8px;
}
</style>
