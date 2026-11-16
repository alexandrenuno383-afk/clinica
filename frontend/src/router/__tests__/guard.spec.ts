import { beforeEach, describe, expect, it } from 'vitest'
import { createPinia, setActivePinia } from 'pinia'
import { createMemoryHistory, createRouter } from 'vue-router'
import { useAuthStore } from '@/stores/auth'
import type { Me } from '@/types'
import { nextPath } from '../next'
import { guard } from '../index'

const vazio = { render: () => null }

function montarRouter() {
  const router = createRouter({
    history: createMemoryHistory(),
    routes: [
      { path: '/', name: 'inicio', component: vazio },
      { path: '/login', name: 'login', meta: { public: true }, component: vazio },
      { path: '/consultas', name: 'consultas', component: vazio },
      { path: '/gestao', name: 'gestao', meta: { papeis: ['gestor'] }, component: vazio },
      { path: '/sem-permissao', name: 'sem-permissao', component: vazio },
    ],
  })
  router.beforeEach(guard)
  return router
}

function entrarComo(papel: Me['papel']) {
  const auth = useAuthStore()
  auth.access = 'A1'
  auth.user = { id: 1, username: 'x', nome: 'X', papel, groups: [] }
}

beforeEach(() => {
  localStorage.clear()
  setActivePinia(createPinia())
})

describe('guard do router', () => {
  it('rota privada sem sessão vai para /login com a rota pedida em next', async () => {
    const router = montarRouter()
    await router.push('/consultas?estado=marcada&page=2')
    expect(router.currentRoute.value.name).toBe('login')
    expect(router.currentRoute.value.query.next).toBe('/consultas?estado=marcada&page=2')
  })

  it('as rotas são privadas por omissão (o / também pede sessão)', async () => {
    const router = montarRouter()
    await router.push('/')
    expect(router.currentRoute.value.name).toBe('login')
  })

  it('com sessão, a rota abre; e /login volta ao início', async () => {
    const router = montarRouter()
    entrarComo('cliente')
    await router.push('/consultas')
    expect(router.currentRoute.value.name).toBe('consultas')
    await router.push('/login')
    expect(router.currentRoute.value.name).toBe('inicio')
  })

  it('uma rota só de gestor recusa o cliente e abre ao gestor', async () => {
    const router = montarRouter()
    entrarComo('cliente')
    await router.push('/gestao')
    expect(router.currentRoute.value.name).toBe('sem-permissao')

    entrarComo('gestor')
    await router.push('/gestao')
    expect(router.currentRoute.value.name).toBe('gestao')
  })

  it('o next só aceita caminhos internos (sem open redirect)', () => {
    expect(nextPath('/consultas/3')).toBe('/consultas/3')
    expect(nextPath('//evil.example')).toBe('/')
    expect(nextPath('https://evil.example')).toBe('/')
    expect(nextPath(undefined)).toBe('/')
  })
})
