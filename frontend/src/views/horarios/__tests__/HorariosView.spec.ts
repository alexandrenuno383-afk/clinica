import { afterEach, describe, expect, it, vi } from 'vitest'
import { flushPromises } from '@vue/test-utils'
import { json, page, problem, stubFetch } from '@/__tests__/fetch-stub'
import type { Horario } from '@/types'
import HorariosView from '../HorariosView.vue'
import HorarioFormView from '../HorarioFormView.vue'
import { montarEcra } from '@/views/consultas/__tests__/montar'

afterEach(() => vi.unstubAllGlobals())

function horario(extra: Partial<Horario> = {}): Horario {
  return {
    id: 5,
    veterinario: 2,
    dia_semana: 1,
    hora_inicio: '09:00:00',
    hora_fim: '12:00:00',
    ativo: true,
    ...extra,
  }
}

const veterinaria = {
  id: 2,
  nome: 'Dra. Ana',
  especialidade: 'geral',
  ativo: true,
}

describe('HorariosView', () => {
  it('mostra o 403 se o papel for revogado depois de abrir o formulário', async () => {
    stubFetch({
      'POST /api/v1/horarios/': () => problem(403, 'Não tem permissão para executar essa ação.'),
    })
    // O backend recalcula o papel por pedido; test_veterinario_perde_permissao_se_o_papel_for_revogado
    // cobre a revogação real do grupo entre abrir o formulário e submeter.
    const { wrapper, router } = await montarEcra(HorarioFormView, '/horarios/novo', 'veterinario')
    await wrapper.find('[name="hora_fim"]').setValue('12:00')
    await wrapper.find('form').trigger('submit')
    await flushPromises()

    expect(wrapper.find('.geral').text()).toBe('Não tem permissão para isto.')
    expect((wrapper.find('[name="hora_fim"]').element as HTMLInputElement).value).toBe('12:00')
    expect(router.currentRoute.value.fullPath).toBe('/horarios/novo')
  })

  it('«Tentar de novo» recupera de um erro e volta a mostrar a lista', async () => {
    const { calls } = stubFetch({
      'GET /api/v1/horarios/': [
        () => problem(503, 'Serviço temporariamente indisponível.'),
        () => page([horario()]),
      ],
      'GET /api/v1/veterinarios/': () => page([veterinaria]),
    })
    const { wrapper } = await montarEcra(HorariosView, '/horarios', 'cliente')
    expect(wrapper.find('[role="alert"]').text()).toContain('Erro no servidor (503).')

    await wrapper.find('[role="alert"] button').trigger('click')
    await flushPromises()

    expect(calls.filter((call) => new URL(call.url).pathname === '/api/v1/horarios/')).toHaveLength(
      2,
    )
    expect(wrapper.find('tr.horario').text()).toContain('Dra. Ana')
    expect(wrapper.find('[role="alert"]').exists()).toBe(false)
  })

  it('filtra usando os parâmetros do URL e só deixa leitura ao cliente', async () => {
    const { calls } = stubFetch({
      'GET /api/v1/horarios/': () => page([horario()]),
      'GET /api/v1/veterinarios/': () => page([veterinaria]),
    })
    const { wrapper } = await montarEcra(
      HorariosView,
      '/horarios?search=Ana&dia_semana=1&ativo=true&page=2',
      'cliente',
    )
    const params = new URL(calls[0]!.url).searchParams
    expect(params.get('search')).toBe('Ana')
    expect(params.get('dia_semana')).toBe('1')
    expect(params.get('ativo')).toBe('true')
    expect(params.get('page')).toBe('2')
    expect(wrapper.find('tr.horario').text()).toContain('Dra. Ana')
    expect(wrapper.text()).not.toContain('Novo horário')
    expect(wrapper.text()).not.toContain('Editar')
  })

  it('o gestor vê cada filtro com um rótulo distinto', async () => {
    stubFetch({
      'GET /api/v1/horarios/': () => page([horario()]),
      'GET /api/v1/veterinarios/': () => page([veterinaria]),
    })
    const { wrapper } = await montarEcra(HorariosView, '/horarios', 'gestor')
    const rotulo = (name: string) =>
      wrapper.find(`[name="${name}"]`).element.closest('label')?.textContent?.trim() ?? ''
    expect(rotulo('search')).toMatch(/^Pesquisa/)
    expect(rotulo('veterinario')).toMatch(/^Veterinário/)
    const rotulos = wrapper.findAll('form.filtros label').map((l) => l.text().split(/\s/)[0])
    expect(new Set(rotulos).size).toBe(rotulos.length)
  })

  it('mostra ao lado do campo os erros 400, incluindo a sobreposição', async () => {
    stubFetch({
      'POST /api/v1/horarios/': [
        () =>
          problem(400, 'Dados inválidos.', {
            hora_fim: ['Tem de ser posterior à hora de início.'],
          }),
        () =>
          problem(400, 'Dados inválidos.', {
            hora_inicio: ['Este horário sobrepõe-se a outro horário ativo.'],
          }),
      ],
    })
    const { wrapper } = await montarEcra(HorarioFormView, '/horarios/novo', 'veterinario')
    await wrapper.find('[name="hora_fim"]').setValue('08:00')
    await wrapper.find('form').trigger('submit')
    await flushPromises()
    expect(wrapper.find('[name="hora_fim"]').element.closest('.field')?.textContent).toContain(
      'Tem de ser posterior à hora de início.',
    )

    await wrapper.find('[name="hora_fim"]').setValue('12:00')
    await wrapper.find('form').trigger('submit')
    await flushPromises()
    expect(wrapper.find('[name="hora_inicio"]').element.closest('.field')?.textContent).toContain(
      'Este horário sobrepõe-se',
    )
  })

  it('o gestor envia o veterinário escolhido ao criar o horário', async () => {
    const { calls } = stubFetch({
      'GET /api/v1/veterinarios/': () => page([veterinaria]),
      'POST /api/v1/horarios/': () => json(201, horario()),
    })
    const { wrapper } = await montarEcra(HorarioFormView, '/horarios/novo', 'gestor')
    await wrapper.find('[name="veterinario"]').setValue('2')
    await wrapper.find('form').trigger('submit')
    await flushPromises()
    const pedido = calls.find((call) => call.method === 'POST')!
    expect(await pedido.json()).toEqual({
      veterinario: 2,
      dia_semana: 0,
      hora_inicio: '09:00',
      hora_fim: '17:00',
      ativo: true,
    })
  })
})
