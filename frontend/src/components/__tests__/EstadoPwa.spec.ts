import { afterEach, beforeEach, expect, it, vi } from 'vitest'
import { createPinia, setActivePinia } from 'pinia'
import { flushPromises, mount } from '@vue/test-utils'
import { createMemoryHistory, createRouter } from 'vue-router'
import { json, stubFetch } from '@/__tests__/fetch-stub'
import { iniciarPwa } from '@/pwa'
import { REFRESH_KEY, useAuthStore } from '@/stores/auth'
import EstadoPwa from '../EstadoPwa.vue'

const maria = { id: 1, username: 'cliente.maria', nome: 'Maria', papel: 'cliente', groups: [] }

/** Abre a aplicação em /login?next=/consultas com a API em baixo só no arranque. */
async function abrirSemApi() {
  localStorage.setItem(REFRESH_KEY, 'R0')
  stubFetch({
    'POST /api/v1/auth/token/refresh/': [
      () => Promise.reject(new TypeError('Failed to fetch')),
      () => json(200, { access: 'A1', refresh: 'R1' }),
    ],
    'GET /api/v1/me/': () => json(200, maria),
  })
  await useAuthStore().restore()
  const router = createRouter({
    history: createMemoryHistory(),
    routes: [{ path: '/:p(.*)*', component: { template: '<i />' } }],
  })
  await router.push('/login?next=/consultas')
  return { router, wrapper: mount(EstadoPwa, { global: { plugins: [router] } }) }
}

iniciarPwa()

beforeEach(() => {
  localStorage.clear()
  setActivePinia(createPinia())
})

afterEach(() => {
  window.dispatchEvent(new Event('online'))
  vi.unstubAllGlobals()
})

it('com rede mas sem resposta da API, avisa e retoma a sessão no botão', async () => {
  const { router, wrapper } = await abrirSemApi()
  expect(wrapper.text()).toContain('Não foi possível contactar a clínica')

  await wrapper.get('button').trigger('click')
  await flushPromises()

  expect(router.currentRoute.value.fullPath).toBe('/consultas')
  expect(wrapper.text()).toBe('')
})

it('sem rede avisa, e quando a ligação volta retoma a sessão sozinha', async () => {
  const { router, wrapper } = await abrirSemApi()
  window.dispatchEvent(new Event('offline'))
  await flushPromises()
  expect(wrapper.text()).toContain('Sem ligação à internet')

  window.dispatchEvent(new Event('online'))
  await flushPromises()

  expect(router.currentRoute.value.fullPath).toBe('/consultas')
})

it('só oferece a instalação quando o browser o permite', async () => {
  const router = createRouter({
    history: createMemoryHistory(),
    routes: [{ path: '/', component: EstadoPwa }],
  })
  const wrapper = mount(EstadoPwa, { global: { plugins: [router] } })
  expect(wrapper.find('button').exists()).toBe(false)

  const prompt = vi.fn<() => Promise<void>>().mockResolvedValue()
  window.dispatchEvent(Object.assign(new Event('beforeinstallprompt'), { prompt }))
  await flushPromises()
  await wrapper.get('button').trigger('click')

  expect(prompt).toHaveBeenCalledOnce()
  expect(wrapper.find('button').exists()).toBe(false)
})
