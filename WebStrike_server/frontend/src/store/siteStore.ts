import { defineStore } from 'pinia'
import { ref } from 'vue'

export interface SiteConfigJson {
  login_path_hidden: boolean
  anonymous_root_redirect_url: string | null
  login_path: string
  /** 内置 nginx 或自定义模板 ID */
  decoy_template: string
}

const LOGIN_PATH_STORAGE = 'webstrike_login_path'

function normalizeDecoyTemplate(raw: unknown): string {
  const s = String(raw ?? 'nginx').trim().toLowerCase() || 'nginx'
  if (s === 'nginx') return 'nginx'
  if (/^[a-f0-9]{24}$/i.test(s)) return s.toLowerCase()
  return 'nginx'
}

export const useSiteStore = defineStore('site', () => {
  const loginPathHidden = ref(false)
  const anonymousRootRedirect = ref<string | null>(null)
  const loginPath = ref('/login')
  const decoyTemplate = ref<string>('nginx')
  const loaded = ref(false)

  function applyConfig(c: Partial<SiteConfigJson>) {
    loginPathHidden.value = !!c.login_path_hidden
    anonymousRootRedirect.value =
      c.anonymous_root_redirect_url != null && String(c.anonymous_root_redirect_url).trim()
        ? String(c.anonymous_root_redirect_url).trim()
        : null
    const lp = (c.login_path || '/login').trim() || '/login'
    loginPath.value = lp.startsWith('/') ? lp : `/${lp}`
    decoyTemplate.value = normalizeDecoyTemplate(c.decoy_template)
    try {
      localStorage.setItem(LOGIN_PATH_STORAGE, loginPath.value)
    } catch {
      /* ignore */
    }
    loaded.value = true
  }

  function setFromJson(raw: unknown) {
    const o = raw as Record<string, unknown>
    applyConfig({
      login_path_hidden: !!o.login_path_hidden,
      anonymous_root_redirect_url:
        o.anonymous_root_redirect_url == null
          ? null
          : String(o.anonymous_root_redirect_url),
      login_path: typeof o.login_path === 'string' ? o.login_path : '/login',
      decoy_template: typeof o.decoy_template === 'string' ? o.decoy_template : 'nginx',
    })
  }

  return {
    loginPathHidden,
    anonymousRootRedirect,
    loginPath,
    decoyTemplate,
    loaded,
    applyConfig,
    setFromJson,
  }
})
