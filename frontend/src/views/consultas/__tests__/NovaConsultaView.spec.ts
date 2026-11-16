import { afterEach, describe, expect, it, vi } from 'vitest'
import { flushPromises, type VueWrapper } from '@vue/test-utils'
import { json, page, problem, stubFetch } from '@/__tests__/fetch-stub'
import NovaConsultaView from '../NovaConsultaView.vue'
import { consulta, montarEcra } from './montar'

afterEach(() => vi.unstubAllGlobals())

const opcoes = {
  'GET /api/v1/animais/': () =>
    page([{ id: 3, dono: 1, dono_nome: 'Maria', nome: 'Rex', especie: 'cao', arquivado: false }]),
  'GET /api/v1/veterinarios/': () => page([{ id: 2, nome: 'Dra. Ana', especialidade: 'geral' }]),
  'GET /api/v1/servicos/': () =>
    page([
      { id: 4, codigo: 'VAC', nome: 'Vacinação', preco: '35.00' },
      { id: 5, codigo: 'CON', nome: 'Consulta geral', preco: '40.00' },
    ]),
}

async function preencher(w: VueWrapper) {
  await w.find('select[name="animal"]').setValue('3')
  await w.find('select[name="veterinario"]').setValue('2')
  await w.find('input[name="inicio"]').setValue('2030-01-10T10:00')
  await w.find('select[name="linhas.0.servico"]').setValue('4')
}

/** Mensagens de erro ao lado do campo `name` (dentro do mesmo FormField). */
const errosDe = (w: VueWrapper, name: string) =>
  w.find(`[name="${name}"]`).element.closest('.field')!.querySelector('[role="alert"]')?.textContent

describe('NovaConsultaView', () => {
  it('envia a consulta e as linhas numa só chamada e abre o detalhe', async () => {
    const { calls } = stubFetch({
      ...opcoes,
      'POST /api/v1/consultas/': () => json(201, consulta({ id: 9 })),
    })
    const { wrapper, router } = await montarEcra(NovaConsultaView, '/consultas/nova', 'cliente')
    await preencher(wrapper)
    await wrapper.find('button.juntar').trigger('click')
    await wrapper.find('select[name="linhas.1.servico"]').setValue('5')
    await wrapper.find('input[name="linhas.1.quantidade"]').setValue('2')
    expect(wrapper.text()).toMatch(/Total estimado: 115,00\s€/)

    await wrapper.find('form').trigger('submit')
    await flushPromises()

    const corpo = await calls[calls.length - 1]!.json()
    expect(corpo).toMatchObject({
      animal: 3,
      veterinario: 2,
      linhas: [
        { servico: 4, quantidade: 1 },
        { servico: 5, quantidade: 2 },
      ],
    })
    expect(corpo.inicio).toBe(new Date('2030-01-10T10:00').toISOString())
    expect(router.currentRoute.value.fullPath).toBe('/consultas/9')
  })

  it('um 400 da API põe cada erro ao lado do seu campo, incluindo o da linha', async () => {
    stubFetch({
      ...opcoes,
      'POST /api/v1/consultas/': () =>
        problem(400, 'Os dados enviados não são válidos.', {
          inicio: ['O veterinário não está disponível nesse horário.'],
          linhas: [{ quantidade: ['Certifique-se que este valor é maior ou igual a 1.'] }],
        }),
    })
    const { wrapper, router } = await montarEcra(NovaConsultaView, '/consultas/nova', 'cliente')
    await preencher(wrapper)
    await wrapper.find('input[name="linhas.0.quantidade"]').setValue('0')

    await wrapper.find('form').trigger('submit')
    await flushPromises()

    expect(errosDe(wrapper, 'inicio')).toBe('O veterinário não está disponível nesse horário.')
    expect(errosDe(wrapper, 'linhas.0.quantidade')).toBe(
      'Certifique-se que este valor é maior ou igual a 1.',
    )
    expect(errosDe(wrapper, 'animal')).toBeUndefined()
    expect(wrapper.find('.geral').text()).toBe('Corrija os campos assinalados.')
    expect(router.currentRoute.value.fullPath).toBe('/consultas/nova')
  })

  it('o 409 do horário ocupado aparece como mensagem geral', async () => {
    stubFetch({
      ...opcoes,
      'POST /api/v1/consultas/': () =>
        problem(409, 'O veterinário já tem uma consulta marcada a essa hora.'),
    })
    const { wrapper } = await montarEcra(NovaConsultaView, '/consultas/nova', 'cliente')
    await preencher(wrapper)

    await wrapper.find('form').trigger('submit')
    await flushPromises()

    expect(wrapper.find('.geral').text()).toBe(
      'O veterinário já tem uma consulta marcada a essa hora.',
    )
  })

  it('sem animal nem serviço não chega a enviar e assinala os campos', async () => {
    const { calls } = stubFetch(opcoes)
    const { wrapper } = await montarEcra(NovaConsultaView, '/consultas/nova', 'cliente')

    await wrapper.find('form').trigger('submit')
    await flushPromises()

    expect(calls.filter((r) => r.method === 'POST')).toHaveLength(0)
    expect(errosDe(wrapper, 'animal')).toBe('Escolha o animal.')
    expect(errosDe(wrapper, 'linhas.0.servico')).toBe('Escolha o serviço.')
  })

  it('um cliente sem animais vê o estado vazio em vez do formulário', async () => {
    stubFetch({ ...opcoes, 'GET /api/v1/animais/': () => page([]) })
    const { wrapper } = await montarEcra(NovaConsultaView, '/consultas/nova', 'cliente')
    expect(wrapper.find('form').exists()).toBe(false)
    expect(wrapper.text()).toContain('Ainda não tem animais registados')
  })
})
