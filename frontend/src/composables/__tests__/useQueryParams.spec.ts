import { describe, expect, it } from 'vitest'
import { mount } from '@vue/test-utils'
import { defineComponent } from 'vue'
import { createMemoryHistory, createRouter } from 'vue-router'
import { useQueryParams } from '../useQueryParams'

async function montar(url: string) {
  const router = createRouter({
    history: createMemoryHistory(),
    routes: [{ path: '/lista', component: { render: () => null } }],
  })
  await router.push(url)
  let params!: ReturnType<typeof useQueryParams>
  const Comp = defineComponent({
    setup() {
      params = useQueryParams()
      return () => null
    },
  })
  mount(Comp, { global: { plugins: [router] } })
  return { router, params }
}

describe('useQueryParams', () => {
  it('lê texto, inteiros e ids do URL, com valores seguros por omissão', async () => {
    const { params } = await montar('/lista?search=rex&page=abc&animal=7')
    expect(params.texto('search')).toBe('rex')
    expect(params.inteiro('page')).toBe(1)
    expect(params.id('animal')).toBe(7)
    expect(params.id('veterinario')).toBeUndefined()
  })

  it('mudar um filtro volta à página 1; mudar a página mantém o filtro', async () => {
    const { router, params } = await montar('/lista?search=rex&page=3')
    await params.mudar({ estado: 'marcada' })
    expect(router.currentRoute.value.query).toEqual({ search: 'rex', estado: 'marcada' })

    await params.mudar({ page: 2 })
    expect(router.currentRoute.value.query).toEqual({ search: 'rex', estado: 'marcada', page: '2' })

    await params.mudar({ search: '' })
    expect(router.currentRoute.value.query).toEqual({ estado: 'marcada' })
  })
})
