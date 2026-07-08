import { createApp } from 'vue'
import { createPinia } from 'pinia'
import ElementPlus from 'element-plus'
import 'element-plus/dist/index.css'
import * as ElementPlusIconsVue from '@element-plus/icons-vue'
import './style.css'
import App from './App.vue'
import router from './router'
import { HTTP_ORIGIN } from './api/config'
import { useSiteStore } from './store/siteStore'
import { useAuthStore } from './store/authStore'

const pinia = createPinia()
const siteStore = useSiteStore(pinia)
const authStore = useAuthStore(pinia)

async function fetchSiteConfig() {
  try {
    const base = HTTP_ORIGIN.replace(/\/$/, '')
    const r = await fetch(`${base}/api/v1/public/site-config`)
    if (r.ok) siteStore.setFromJson(await r.json())
    else siteStore.setFromJson({})
  } catch {
    siteStore.setFromJson({})
  }
}

async function bootstrap() {
  await fetchSiteConfig()

  if (
    window.location.pathname === '/' &&
    !authStore.accessToken &&
    siteStore.loginPathHidden &&
    siteStore.anonymousRootRedirect
  ) {
    window.location.replace(siteStore.anonymousRootRedirect)
    return
  }

  /* 伪装根路径：跳转后端 /public/root-entry（内置 nginx 或库中自定义 HTML，与「查看源代码」一致） */
  if (
    window.location.pathname === '/' &&
    !authStore.accessToken &&
    siteStore.loginPathHidden &&
    !siteStore.anonymousRootRedirect
  ) {
    const base = HTTP_ORIGIN.replace(/\/$/, '')
    window.location.replace(`${base}/api/v1/public/root-entry`)
    return
  }

  const loginPath = siteStore.loginPath

  router.addRoute({
    path: loginPath,
    name: 'Login',
    component: () => import('./views/Login.vue'),
    meta: { public: true },
  })

  router.beforeEach(async (to, _from, next) => {
    const isRootPath = to.path === '/' || to.path === ''

    if (isRootPath && !authStore.accessToken) {
      if (siteStore.loginPathHidden && siteStore.anonymousRootRedirect) {
        window.location.replace(siteStore.anonymousRootRedirect)
        return
      }
      if (siteStore.loginPathHidden && !siteStore.anonymousRootRedirect) {
        const base = HTTP_ORIGIN.replace(/\/$/, '')
        window.location.replace(`${base}/api/v1/public/root-entry`)
        return
      }
      next({ path: siteStore.loginPath, query: { redirect: to.fullPath } })
      return
    }

    if (to.meta.public) {
      if (authStore.accessToken && to.name === 'Login') {
        next({ path: '/' })
        return
      }
      next()
      return
    }

    if (!authStore.accessToken) {
      next({ path: siteStore.loginPath, query: { redirect: to.fullPath } })
      return
    }
    next()
  })

  const app = createApp(App)
  for (const [key, component] of Object.entries(ElementPlusIconsVue)) {
    app.component(key, component)
  }

  app.use(pinia)
  app.use(router)
  app.use(ElementPlus)
  app.mount('#app')
}

void bootstrap()
