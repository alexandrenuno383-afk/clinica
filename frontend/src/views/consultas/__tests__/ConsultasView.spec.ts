import { afterEach, describe, expect, it, vi } from 'vitest'
import { flushPromises } from '@vue/test-utils'
import { json, page, stubFetch } from '@/__tests__/fetch-stub'
import ConsultasView from '../ConsultasView.vue'
import { consulta, montarEcra } from './montar'

afterEach(() => vi.unstubAllGlobals())

describe('ConsultasView', () => {
  it('a pesquisa, o estado e a página do URL vão no pedido à API', async () => {
    const { calls } = stubFetch({ 'GET /api/v1/consultas/': () => page([consulta()]) })

    const { wrapper } = await montarEcra(
      ConsultasView,
      '/consultas?search=rex&estado=marcada&page=2&estado_x=1',
      'cliente',
    )

    const params = new URL(calls[0]!.url).searchParams
    expect(params.get('search')).toBe('rex')
    expect(params.get('estado')).toBe('marcada')
    expect(params.get('page')).toBe('2')
    expect(wrapper.find('h1').text()).toBe('As minhas consultas')
    expect(wrapper.findAll('tr.consulta')).toHaveLength(1)
    expect(wrapper.find('tr.consulta').text()).toContain('Rex')
  })

  it('mudar o filtro de estado muda o URL e volta à página 1', async () => {
    stubFetch({ 'GET /api/v1/consultas/': () => page([]) })
    const { wrapper, router } = await montarEcra(ConsultasView, '/consultas?page=3', 'gestor')

    await wrapper.find('select[name="estado"]').setValue('realizada')
    await flushPromises()

    expect(router.currentRoute.value.query).toEqual({ estado: 'realizada' })
    expect(wrapper.text()).toContain('Não há consultas com estes filtros.')
  })

  it('o veterinário não vê o botão de nova consulta (a API recusa-lho)', async () => {
    stubFetch({ 'GET /api/v1/consultas/': () => page([consulta()]) })
    const { wrapper } = await montarEcra(ConsultasView, '/consultas', 'veterinario')
    expect(wrapper.text()).not.toContain('Nova consulta')
  })

  it('erro ao carregar: mensagem e Retry que volta a pedir', async () => {
    const { calls } = stubFetch({
      'GET /api/v1/consultas/': [() => json(500, {}), () => page([consulta()])],
    })
    const { wrapper } = await montarEcra(ConsultasView, '/consultas', 'cliente')
    expect(wrapper.find('[role="alert"]').text()).toContain('Erro no servidor (500)')

    await wrapper.find('[role="alert"] button').trigger('click')
    await flushPromises()

    expect(calls).toHaveLength(2)
    expect(wrapper.findAll('tr.consulta')).toHaveLength(1)
  })
})
