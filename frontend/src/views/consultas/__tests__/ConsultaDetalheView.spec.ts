import { afterEach, describe, expect, it, vi } from 'vitest'
import { flushPromises } from '@vue/test-utils'
import { json, problem, stubFetch } from '@/__tests__/fetch-stub'
import ConsultaDetalheView from '../ConsultaDetalheView.vue'
import { consulta, montarEcra } from './montar'

afterEach(() => vi.unstubAllGlobals())

const botoes = (w: { findAll: (s: string) => { text: () => string }[] }) =>
  w.findAll('.acoes button').map((b) => b.text())

describe('ConsultaDetalheView', () => {
  it('mostra as linhas e o total da API', async () => {
    stubFetch({ 'GET /api/v1/consultas/7/': () => json(200, consulta()) })
    const { wrapper } = await montarEcra(ConsultaDetalheView, '/consultas/7', 'cliente', { id: 7 })
    expect(wrapper.findAll('tr.linha')).toHaveLength(1)
    expect(wrapper.find('tr.linha').text()).toContain('Vacinação')
    expect(wrapper.find('.total').text()).toMatch(/35,00\s€/)
  })

  it('o veterinário vê «realizar»; o cliente só vê «cancelar»', async () => {
    stubFetch({ 'GET /api/v1/consultas/7/': () => json(200, consulta()) })
    const vet = await montarEcra(ConsultaDetalheView, '/consultas/7', 'veterinario', { id: 7 })
    expect(botoes(vet.wrapper)).toEqual(['Marcar como realizada', 'Cancelar consulta'])

    stubFetch({ 'GET /api/v1/consultas/7/': () => json(200, consulta()) })
    const cliente = await montarEcra(ConsultaDetalheView, '/consultas/7', 'cliente', { id: 7 })
    expect(botoes(cliente.wrapper)).toEqual(['Cancelar consulta'])
  })

  it('uma consulta realizada não tem ações de estado', async () => {
    stubFetch({ 'GET /api/v1/consultas/7/': () => json(200, consulta({ estado: 'realizada' })) })
    const { wrapper } = await montarEcra(ConsultaDetalheView, '/consultas/7', 'gestor', { id: 7 })
    expect(botoes(wrapper)).toEqual([])
  })

  it('só mostra «Pagar» ao dono e numa consulta realizada', async () => {
    stubFetch({
      'GET /api/v1/consultas/7/': () => json(200, consulta({ estado: 'realizada' })),
      'GET /api/v1/animais/3/': () => json(200, {
        id: 3, dono: 1, dono_nome: 'cliente', nome: 'Rex', especie: 'cao',
        arquivado: false, criado_em: '2030-01-01T10:00:00Z',
      }),
    })
    const dono = await montarEcra(ConsultaDetalheView, '/consultas/7', 'cliente', { id: 7 })
    expect(dono.wrapper.find('button').text()).toBe('Pagar')

    stubFetch({
      'GET /api/v1/consultas/7/': () => json(200, consulta({ estado: 'realizada' })),
      'GET /api/v1/animais/3/': () => json(200, {
        id: 3, dono: 2, dono_nome: 'outro', nome: 'Rex', especie: 'cao',
        arquivado: false, criado_em: '2030-01-01T10:00:00Z',
      }),
    })
    const alheio = await montarEcra(ConsultaDetalheView, '/consultas/7', 'cliente', { id: 7 })
    expect(alheio.wrapper.findAll('button').some((button) => button.text() === 'Pagar')).toBe(false)

    stubFetch({ 'GET /api/v1/consultas/7/': () => json(200, consulta()) })
    const marcada = await montarEcra(ConsultaDetalheView, '/consultas/7', 'cliente', { id: 7 })
    expect(marcada.wrapper.findAll('button').some((button) => button.text() === 'Pagar')).toBe(false)
  })

  it.each(['pendente', 'pago'] as const)(
    'não mostra «Pagar» quando o pagamento está %s',
    async (pagamento_estado) => {
      stubFetch({
        'GET /api/v1/consultas/7/': () =>
          json(200, consulta({ estado: 'realizada', pagamento_estado })),
        'GET /api/v1/animais/3/': () => json(200, {
          id: 3, dono: 1, dono_nome: 'cliente', nome: 'Rex', especie: 'cao',
          arquivado: false, criado_em: '2030-01-01T10:00:00Z',
        }),
      })
      const { wrapper } = await montarEcra(ConsultaDetalheView, '/consultas/7', 'cliente', {
        id: 7,
      })
      expect(wrapper.findAll('button').some((button) => button.text() === 'Pagar')).toBe(false)
    },
  )

  it('realizar atualiza o estado com a resposta da API', async () => {
    stubFetch({
      'GET /api/v1/consultas/7/': () => json(200, consulta()),
      'POST /api/v1/consultas/7/realizar/': () => json(200, consulta({ estado: 'realizada' })),
    })
    const { wrapper } = await montarEcra(ConsultaDetalheView, '/consultas/7', 'veterinario', {
      id: 7,
    })

    await wrapper.find('.acoes button').trigger('click')
    await flushPromises()

    expect(wrapper.find('.estado').text()).toBe('Realizada')
    expect(wrapper.find('[role="status"]').text()).toBe('Consulta realizada.')
  })

  it('um 409 mostra o detail da API e deixa a consulta visível', async () => {
    stubFetch({
      'GET /api/v1/consultas/7/': () => json(200, consulta()),
      'POST /api/v1/consultas/7/realizar/': () =>
        problem(409, 'A consulta está cancelada; só se realizam consultas marcadas.'),
    })
    const { wrapper } = await montarEcra(ConsultaDetalheView, '/consultas/7', 'gestor', { id: 7 })

    await wrapper.find('.acoes button').trigger('click')
    await flushPromises()

    expect(wrapper.find('[role="alert"]').text()).toBe(
      'A consulta está cancelada; só se realizam consultas marcadas.',
    )
    expect(wrapper.find('h1').text()).toBe('Consulta de Rex')
  })

  it('o cliente não cancela a menos de 24 h (botão desligado, com a regra)', async () => {
    const amanhaCedo = new Date(Date.now() + 2 * 60 * 60 * 1000).toISOString()
    stubFetch({ 'GET /api/v1/consultas/7/': () => json(200, consulta({ inicio: amanhaCedo })) })
    const { wrapper } = await montarEcra(ConsultaDetalheView, '/consultas/7', 'cliente', { id: 7 })

    expect(wrapper.find('button.cancelar').attributes('disabled')).toBeDefined()
    expect(wrapper.text()).toContain('Só pode cancelar ou reagendar até 24 h antes')
    expect(wrapper.find('form.reagendar').exists()).toBe(false)
  })

  it('reagendar envia a nova hora em UTC e mostra a consulta atualizada', async () => {
    const { calls } = stubFetch({
      'GET /api/v1/consultas/7/': () => json(200, consulta()),
      'PATCH /api/v1/consultas/7/': () =>
        json(200, consulta({ inicio: '2030-02-05T15:30:00Z', atualizado_em: 'depois' })),
    })
    const { wrapper } = await montarEcra(ConsultaDetalheView, '/consultas/7', 'cliente', { id: 7 })
    await wrapper.find('#novo-inicio').setValue('2030-02-05T15:30')

    await wrapper.find('form.reagendar').trigger('submit')
    await flushPromises()

    expect(await calls[1]!.json()).toEqual({ inicio: new Date('2030-02-05T15:30').toISOString() })
    expect(wrapper.find('[role="status"]').text()).toBe('Consulta reagendada.')
  })

  it('reagendar para um horário ocupado mostra o 409 e mantém a data escrita', async () => {
    stubFetch({
      'GET /api/v1/consultas/7/': () => json(200, consulta()),
      'PATCH /api/v1/consultas/7/': () =>
        problem(409, 'O veterinário já tem uma consulta marcada nesse horário.'),
    })
    const { wrapper } = await montarEcra(ConsultaDetalheView, '/consultas/7', 'gestor', { id: 7 })
    await wrapper.find('#novo-inicio').setValue('2030-02-05T15:30')

    await wrapper.find('form.reagendar').trigger('submit')
    await flushPromises()

    expect(wrapper.find('[role="alert"]').text()).toContain('já tem uma consulta marcada')
    expect((wrapper.find('#novo-inicio').element as HTMLInputElement).value).toBe(
      '2030-02-05T15:30',
    )
  })

  it('o veterinário não vê «Reagendar» (a API dá-lhe 403)', async () => {
    stubFetch({ 'GET /api/v1/consultas/7/': () => json(200, consulta()) })
    const { wrapper } = await montarEcra(ConsultaDetalheView, '/consultas/7', 'veterinario', {
      id: 7,
    })
    expect(wrapper.find('form.reagendar').exists()).toBe(false)
  })
})
