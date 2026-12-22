import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { createPinia, setActivePinia } from 'pinia'
import { api, ApiError, authHooks, unwrap } from '@/api/client'
import { json, page, stubFetch } from '@/__tests__/fetch-stub'
import { REFRESH_KEY, useAuthStore } from '../auth'

const maria = { id: 1, username: 'cliente.maria', nome: 'Maria', papel: 'cliente', groups: [] }

beforeEach(() => {
  localStorage.clear()
  setActivePinia(createPinia())
})

afterEach(() => {
  vi.unstubAllGlobals()
  authHooks.onExpired = () => {}
})

const loginRoutes = () => ({
  'POST /api/v1/auth/token/': () => json(200, { access: 'A1', refresh: 'R1' }),
  'GET /api/v1/me/': () => json(200, maria),
})

describe('auth store', () => {
  it('login guarda o refresh em localStorage, o access só em memória, e carrega o /me/', async () => {
    const { calls } = stubFetch(loginRoutes())
    const auth = useAuthStore()

    await auth.login('cliente.maria', 'demo-pass-2026')

    expect(localStorage.getItem(REFRESH_KEY)).toBe('R1')
    expect(Object.values(localStorage)).not.toContain('A1')
    expect(auth.access).toBe('A1')
    expect(auth.user).toEqual(maria)
    expect(auth.isCliente).toBe(true)
    expect(auth.isGestor).toBe(false)
    expect(await calls[0]!.json()).toEqual({
      username: 'cliente.maria',
      password: 'demo-pass-2026',
    })
    // O login não leva Bearer; o /me/ já leva o access novo
    expect(calls[0]!.headers.get('Authorization')).toBeNull()
    expect(calls[1]!.headers.get('Authorization')).toBe('Bearer A1')
  })

  it('o papel vem do campo papel do /me/', async () => {
    stubFetch({
      ...loginRoutes(),
      'GET /api/v1/me/': () => json(200, { ...maria, papel: 'gestor' }),
    })
    const auth = useAuthStore()
    await auth.login('gestor', 'demo-pass-2026')
    expect(auth.isGestor).toBe(true)
    expect(auth.isCliente).toBe(false)
  })

  it('login falhado lança ApiError 401 e não guarda nada', async () => {
    stubFetch({ 'POST /api/v1/auth/token/': () => json(401, { detail: 'Credenciais inválidas' }) })
    const auth = useAuthStore()
    await expect(auth.login('x', 'errada')).rejects.toMatchObject({ status: 401 })
    expect(localStorage.getItem(REFRESH_KEY)).toBeNull()
    expect(auth.isLoggedIn).toBe(false)
  })

  it('restore (F5) renova com o refresh guardado e carrega o /me/', async () => {
    localStorage.setItem(REFRESH_KEY, 'R0')
    const { calls } = stubFetch({
      'POST /api/v1/auth/token/refresh/': () => json(200, { access: 'A1', refresh: 'R1' }),
      'GET /api/v1/me/': () => json(200, maria),
    })
    const auth = useAuthStore()

    await auth.restore()

    expect(await calls[0]!.json()).toEqual({ refresh: 'R0' })
    expect(localStorage.getItem(REFRESH_KEY)).toBe('R1')
    expect(auth.isLoggedIn).toBe(true)
  })

  it('abrir sem rede (ou com a API em baixo) não perde a sessão guardada', async () => {
    localStorage.setItem(REFRESH_KEY, 'R0')
    stubFetch({
      'POST /api/v1/auth/token/refresh/': [
        () => Promise.reject(new TypeError('Failed to fetch')),
        () => json(503, {}),
        () => json(200, { access: 'A1', refresh: 'R1' }),
      ],
      'GET /api/v1/me/': () => json(200, maria),
    })
    const auth = useAuthStore()
    for (let i = 0; i < 2; i++) {
      await auth.restore()
      expect(auth.isLoggedIn).toBe(false)
      expect(localStorage.getItem(REFRESH_KEY)).toBe('R0')
    }

    await auth.restore() // a ligação voltou
    expect(auth.isLoggedIn).toBe(true)
  })

  it('um refresh recusado pela API (401) limpa a sessão', async () => {
    localStorage.setItem(REFRESH_KEY, 'R0')
    stubFetch({ 'POST /api/v1/auth/token/refresh/': () => json(401, {}) })
    const auth = useAuthStore()
    await auth.restore()
    expect(localStorage.getItem(REFRESH_KEY)).toBeNull()
  })

  it('logout põe o refresh na blacklist e limpa a sessão', async () => {
    const { calls } = stubFetch({
      ...loginRoutes(),
      'POST /api/v1/auth/logout/': () => new Response(null, { status: 205 }),
    })
    const auth = useAuthStore()
    await auth.login('cliente.maria', 'demo-pass-2026')

    await auth.logout()

    expect(await calls[2]!.json()).toEqual({ refresh: 'R1' })
    expect(auth.isLoggedIn).toBe(false)
    expect(auth.user).toBeNull()
    expect(localStorage.getItem(REFRESH_KEY)).toBeNull()
  })
})

describe('renovação a um 401', () => {
  async function loggedIn() {
    stubFetch(loginRoutes())
    const auth = useAuthStore()
    await auth.login('cliente.maria', 'demo-pass-2026')
    return auth
  }

  it('renova uma vez e repete o pedido com o access novo', async () => {
    const auth = await loggedIn()
    const { calls } = stubFetch({
      'GET /api/v1/consultas/': [() => json(401, { detail: 'Token expirado' }), () => page([])],
      'POST /api/v1/auth/token/refresh/': () => json(200, { access: 'A2', refresh: 'R2' }),
    })

    const resultado = await unwrap(api.GET('/api/v1/consultas/'))

    expect(resultado.count).toBe(0)
    expect(calls.map((r) => r.headers.get('Authorization'))).toEqual([
      'Bearer A1',
      null,
      'Bearer A2',
    ])
    expect(auth.access).toBe('A2')
    expect(localStorage.getItem(REFRESH_KEY)).toBe('R2')
  })

  it('pedidos em simultâneo partilham uma só renovação', async () => {
    await loggedIn()
    const { calls } = stubFetch({
      'GET /api/v1/consultas/': [
        () => json(401, {}),
        () => json(401, {}),
        () => page([]),
        () => page([]),
      ],
      'POST /api/v1/auth/token/refresh/': () => json(200, { access: 'A2', refresh: 'R2' }),
    })

    await Promise.all([api.GET('/api/v1/consultas/'), api.GET('/api/v1/consultas/')])

    expect(calls.filter((r) => r.url.endsWith('/auth/token/refresh/'))).toHaveLength(1)
  })

  it('um segundo 401 depois de renovar não volta a renovar (sem ciclos)', async () => {
    await loggedIn()
    const { calls } = stubFetch({
      'GET /api/v1/consultas/': [() => json(401, {}), () => json(401, {})],
      'POST /api/v1/auth/token/refresh/': () => json(200, { access: 'A2', refresh: 'R2' }),
    })

    const error = await unwrap(api.GET('/api/v1/consultas/')).catch((e: unknown) => e)

    expect((error as ApiError).status).toBe(401)
    expect(calls).toHaveLength(3)
  })

  it('se a renovação falhar, chama onExpired e devolve o 401', async () => {
    const auth = await loggedIn()
    const onExpired = vi.fn<() => void>(() => auth.clear())
    authHooks.onExpired = onExpired
    stubFetch({
      'GET /api/v1/consultas/': () => json(401, { detail: 'expirado' }),
      'POST /api/v1/auth/token/refresh/': () => json(401, { detail: 'Token is blacklisted' }),
    })

    const error = await unwrap(api.GET('/api/v1/consultas/')).catch((e: unknown) => e)

    expect(error).toBeInstanceOf(ApiError)
    expect((error as ApiError).status).toBe(401)
    expect(onExpired).toHaveBeenCalledOnce()
    expect(auth.isLoggedIn).toBe(false)
    expect(localStorage.getItem(REFRESH_KEY)).toBeNull()
  })
})
