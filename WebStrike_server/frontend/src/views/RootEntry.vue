<template>
  <Dashboard v-if="auth.accessToken" />
  <NginxWelcomeDecoy v-else-if="showDecoy" />
</template>

<script setup lang="ts">
import { computed, onMounted, watch } from 'vue'
import { useRouter } from 'vue-router'
import { useAuthStore } from '../store/authStore'
import { useSiteStore } from '../store/siteStore'
import Dashboard from './Dashboard.vue'
import NginxWelcomeDecoy from './NginxWelcomeDecoy.vue'

const auth = useAuthStore()
const site = useSiteStore()
const router = useRouter()

/** 隐藏登录入口且未配置根路径外链时：未登录访问 / 显示类 Nginx 默认页 */
const showDecoy = computed(
  () => site.loginPathHidden && !site.anonymousRootRedirect,
)

function ensureRouteForGuest() {
  if (auth.accessToken) return
  if (showDecoy.value) return
  router.replace(site.loginPath).catch(() => {})
}

onMounted(ensureRouteForGuest)

watch([() => auth.accessToken, showDecoy], ensureRouteForGuest)
</script>
