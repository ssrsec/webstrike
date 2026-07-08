import { defineStore } from 'pinia'
import { ref, computed } from 'vue'

const TOKEN_KEY = 'webstrike_access_token'

export const useAuthStore = defineStore('auth', () => {
  const accessToken = ref<string>(typeof localStorage !== 'undefined' ? localStorage.getItem(TOKEN_KEY) || '' : '')

  const isAuthenticated = computed(() => !!accessToken.value)

  function setToken(token: string) {
    accessToken.value = token
    try {
      if (token) localStorage.setItem(TOKEN_KEY, token)
      else localStorage.removeItem(TOKEN_KEY)
    } catch {
      /* ignore */
    }
  }

  function logout() {
    setToken('')
  }

  return {
    accessToken,
    isAuthenticated,
    setToken,
    logout,
  }
})
