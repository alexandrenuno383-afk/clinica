import { computed, ref } from 'vue'
import { defineStore } from 'pinia'
import { api, ApiError, authHooks, unwrap } from '@/api/client'
import type { Me } from '@/types'

/** Chave do refresh token no localStorage (o access nunca sai da memória). */
export const REFRESH_KEY = 'auth.refresh'

export const useAuthStore = defineStore('auth', () => {
  // access: só em memória (perde-se ao recarregar a página; o refresh repõe-no).
  const access = ref<string | null>(null)
  // refresh: em localStorage, para sobreviver a F5 e a separadores novos.
  const refresh = ref<string | null>(localStorage.getItem(REFRESH_KEY))
  const user = ref<Me | null>(null)

  /** Há sessão guardada, mas a API não respondeu ao arrancar (ver EstadoPwa.vue). */
  const porRetomar = ref(false)

  const isLoggedIn = computed(() => access.value !== null)
  // O papel vem do /me/ (a API calcula-o a partir dos grupos). A interface só
  // esconde o que o papel não pode fazer; quem recusa é sempre a API.
  const papel = computed(() => user.value?.papel ?? null)
  const isGestor = computed(() => papel.value === 'gestor')
  const isVeterinario = computed(() => papel.value === 'veterinario')
  const isCliente = computed(() => papel.value === 'cliente')

  function setRefresh(token: string | null) {
    refresh.value = token
    if (token) localStorage.setItem(REFRESH_KEY, token)
    else localStorage.removeItem(REFRESH_KEY)
  }

  async function loadUser() {
    user.value = await unwrap(api.GET('/api/v1/me/'))
  }

  /** Lança ApiError (401 credenciais erradas, 429 demasiadas tentativas). */
  async function login(username: string, password: string) {
    const tokens = await unwrap(api.POST('/api/v1/auth/token/', { body: { username, password } }))
    access.value = tokens.access
    setRefresh(tokens.refresh)
    porRetomar.value = false
    await loadUser()
  }

  function clear() {
    access.value = null
    user.value = null
    setRefresh(null)
  }

  /** Põe o refresh na blacklist da API (se ainda der) e limpa a sessão local. */
  async function logout() {
    const token = refresh.value
    if (token && access.value) {
      // Melhor esforço: se a API não responder, a sessão local acaba na mesma.
      await api.POST('/api/v1/auth/logout/', { body: { refresh: token } }).catch(() => undefined)
    }
    clear()
  }

  /**
   * true: renovou; false: a API recusou o refresh (a sessão acabou). Sem rede ou com a API
   * em baixo LANÇA o erro: não se sabe se a sessão acabou, por isso o refresh fica guardado.
   */
  async function renew(): Promise<boolean> {
    if (!refresh.value) return false
    try {
      const tokens = await unwrap(
        api.POST('/api/v1/auth/token/refresh/', { body: { refresh: refresh.value } }),
      )
      access.value = tokens.access
      // Rotação: o servidor devolve um refresh novo e põe o antigo na blacklist.
      if (tokens.refresh) setRefresh(tokens.refresh)
      return true
    } catch (e) {
      if (e instanceof ApiError && [400, 401, 403].includes(e.status)) return false
      throw e
    }
  }

  // Uma só renovação de cada vez: com rotação, dois pedidos a renovar com o mesmo
  // refresh fariam o segundo falhar (o token já estaria na blacklist).
  let renewing: Promise<boolean> | null = null
  function refreshAccess(): Promise<boolean> {
    renewing ??= renew().finally(() => {
      renewing = null
    })
    return renewing
  }

  /** No arranque (F5): se houver refresh guardado, renova e carrega o utilizador. */
  async function restore() {
    porRetomar.value = false
    if (!refresh.value) return
    try {
      if (await refreshAccess()) await loadUser()
      else clear()
    } catch {
      // Sem rede (a PWA abre na mesma) ou API em baixo: não há sessão neste arranque, mas o
      // refresh continua guardado para quando a ligação voltar
      access.value = null
      user.value = null
      porRetomar.value = true
    }
  }

  authHooks.getAccess = () => access.value
  authHooks.refresh = refreshAccess

  return {
    access,
    refresh,
    user,
    papel,
    porRetomar,
    isLoggedIn,
    isGestor,
    isVeterinario,
    isCliente,
    login,
    logout,
    clear,
    refreshAccess,
    restore,
  }
})
