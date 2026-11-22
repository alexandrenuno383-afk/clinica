import { afterEach, describe, expect, it, vi } from 'vitest'
import { flushPromises } from '@vue/test-utils'
import type { Animal } from '@/types'
import { json, page, problem, stubFetch } from '@/__tests__/fetch-stub'
import AnimaisView from '../AnimaisView.vue'
import AnimalDetalheView from '../AnimalDetalheView.vue'
import AnimalFormView from '../AnimalFormView.vue'
import { montarEcra } from '@/views/consultas/__tests__/montar'

afterEach(() => vi.unstubAllGlobals())

function animal(extra: Partial<Animal> = {}): Animal {
  return {
    id: 3,
    dono: 1,
    dono_nome: 'Maria Silva',
    nome: 'Rex',
    especie: 'cao',
    raca: 'Labrador',
    data_nascimento: '2020-04-12',
    arquivado: false,
    criado_em: '2026-01-01T10:00:00Z',
    ...extra,
  }
}

describe('AnimaisView', () => {
  it('envia pesquisa, filtros e página do URL e mostra os resultados', async () => {
    const { calls } = stubFetch({ 'GET /api/v1/animais/': () => page([animal()]) })
    const { wrapper } = await montarEcra(
      AnimaisView,
      '/animais?search=rex&especie=cao&arquivado=false&page=2',
      'cliente',
    )
    const params = new URL(calls[0]!.url).searchParams
    expect(params.get('search')).toBe('rex')
    expect(params.get('especie')).toBe('cao')
    expect(params.get('arquivado')).toBe('false')
    expect(params.get('page')).toBe('2')
    expect(wrapper.find('h1').text()).toBe('Os meus animais')
    expect(wrapper.find('tr.animal').text()).toContain('Rex')
    expect(wrapper.find('tr.animal').text()).toContain('Cão')
    expect(wrapper.find('tr.animal').text()).not.toContain('cao')
  })

  it('mostra o estado de carregamento', async () => {
    stubFetch({ 'GET /api/v1/animais/': () => new Promise<Response>(() => {}) })
    const { wrapper } = await montarEcra(AnimaisView, '/animais', 'cliente')
    expect(wrapper.find('[role="status"]').text()).toContain('A carregar')
  })

  it('mostra o estado vazio', async () => {
    stubFetch({ 'GET /api/v1/animais/': () => page([]) })
    const { wrapper } = await montarEcra(AnimaisView, '/animais', 'cliente')
    expect(wrapper.text()).toContain('Não há animais com estes filtros.')
  })

  it('mostra o erro e permite repetir o pedido', async () => {
    const { calls } = stubFetch({
      'GET /api/v1/animais/': [() => json(500, {}), () => page([animal()])],
    })
    const { wrapper } = await montarEcra(AnimaisView, '/animais', 'cliente')
    expect(wrapper.find('[role="alert"]').text()).toContain('Erro no servidor (500)')
    await wrapper.find('[role="alert"] button').trigger('click')
    await flushPromises()
    expect(calls).toHaveLength(2)
    expect(wrapper.find('tr.animal').text()).toContain('Rex')
  })
})

describe('AnimalFormView', () => {
  it('mostra os erros de validação junto aos campos enviados pela API', async () => {
    stubFetch({
      'POST /api/v1/animais/': () =>
        problem(400, 'Os dados enviados não são válidos.', {
          nome: ['Este campo não pode estar em branco.'],
          especie: ['Escolha uma opção válida.'],
        }),
    })
    const { wrapper } = await montarEcra(AnimalFormView, '/animais/novo', 'cliente')
    await wrapper.find('[name="nome"]').setValue('')
    await wrapper.find('form').trigger('submit')
    await flushPromises()
    expect(wrapper.find('[name="nome"]').element.closest('.field')?.textContent).toContain(
      'Este campo não pode estar em branco.',
    )
    expect(wrapper.find('[name="especie"]').element.closest('.field')?.textContent).toContain(
      'Escolha uma opção válida.',
    )
  })
})

describe('AnimalDetalheView', () => {
  it('só arquiva depois de o dono confirmar', async () => {
    const { calls } = stubFetch({
      'GET /api/v1/animais/3/': [() => json(200, animal()), () => json(200, animal({ arquivado: true }))],
      'POST /api/v1/animais/3/arquivar/': () => json(200, animal({ arquivado: true })),
    })
    const confirmar = vi.fn<(mensagem?: string) => boolean>().mockReturnValueOnce(false).mockReturnValueOnce(true)
    vi.stubGlobal('confirm', confirmar)
    const { wrapper } = await montarEcra(AnimalDetalheView, '/animais/3', 'cliente', { id: 3 })
    expect(wrapper.find('dl').text()).toContain('Cão')
    const botao = () => wrapper.findAll('button').find((b) => b.text() === 'Arquivar animal')!

    await botao().trigger('click')
    await flushPromises()
    expect(confirmar).toHaveBeenCalledTimes(1)
    expect(calls.some((c) => c.method === 'POST')).toBe(false)

    await botao().trigger('click')
    await flushPromises()
    expect(calls.filter((c) => c.method === 'POST')).toHaveLength(1)
    expect(wrapper.find('dl').text()).toContain('Arquivado')
  })
})
