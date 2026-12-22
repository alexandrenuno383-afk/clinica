import { afterEach, describe, expect, it, vi } from 'vitest'
import { flushPromises, type VueWrapper } from '@vue/test-utils'
import { json, page, problem, stubFetch } from '@/__tests__/fetch-stub'
import { consulta, montarEcra } from '@/views/consultas/__tests__/montar'
import type { RegistoClinico } from '@/types'
import RegistoDetalheView from '../RegistoDetalheView.vue'
import RegistoFormView from '../RegistoFormView.vue'
import RegistosView from '../RegistosView.vue'

afterEach(() => vi.unstubAllGlobals())

function registo(extra: Partial<RegistoClinico> = {}): RegistoClinico {
  return {
    id: 3,
    consulta: 7,
    animal: 3,
    animal_nome: 'Rex',
    autor: 2,
    autor_nome: 'Dra. Ana',
    diagnostico: 'Otite externa',
    tratamento: 'Gotas 2x/dia',
    observacoes: '',
    peso_kg: '12.50',
    criado_em: '2030-01-10T11:00:00Z',
    atualizado_em: '2030-01-10T11:00:00Z',
    ...extra,
  }
}

const errosDe = (w: VueWrapper, name: string) =>
  w.find(`[name="${name}"]`).element.closest('.field')!.querySelector('[role="alert"]')?.textContent

async function preencher(w: VueWrapper) {
  await w.find('[name="diagnostico"]').setValue('Otite externa')
  await w.find('[name="tratamento"]').setValue('Gotas 2x/dia')
  await w.find('[name="peso_kg"]').setValue('12,5')
}

describe('RegistosView (lista)', () => {
  it('filtra pela consulta do URL; o veterinário vê «Escrever registo», o dono não', async () => {
    const { calls } = stubFetch({ 'GET /api/v1/registos-clinicos/': () => page([registo()]) })
    const vet = await montarEcra(RegistosView, '/registos?consulta=7', 'veterinario')
    expect(new URL(calls[0]!.url).searchParams.get('consulta')).toBe('7')
    expect(vet.wrapper.findAll('tr.registo')).toHaveLength(1)
    expect(vet.wrapper.find('a.novo').exists()).toBe(true)

    stubFetch({ 'GET /api/v1/registos-clinicos/': () => page([registo()]) })
    const dono = await montarEcra(RegistosView, '/registos?consulta=7', 'cliente')
    expect(dono.wrapper.find('a.novo').exists()).toBe(false)
  })

  it('sem registos mostra o estado vazio', async () => {
    stubFetch({ 'GET /api/v1/registos-clinicos/': () => page([]) })
    const { wrapper } = await montarEcra(RegistosView, '/registos', 'cliente')
    expect(wrapper.text()).toContain('Ainda não há registos clínicos.')
  })
})

describe('RegistoDetalheView', () => {
  it('o dono e o gestor só leem; o veterinário pode corrigir', async () => {
    for (const [papel, podeEditar] of [
      ['cliente', false],
      ['gestor', false],
      ['veterinario', true],
    ] as const) {
      stubFetch({ 'GET /api/v1/registos-clinicos/3/': () => json(200, registo()) })
      const { wrapper } = await montarEcra(RegistoDetalheView, '/registos/3', papel, { id: 3 })
      expect(wrapper.find('.diagnostico').text()).toBe('Otite externa')
      expect(wrapper.find('a.editar').exists()).toBe(podeEditar)
    }
  })
})

describe('RegistoFormView', () => {
  const realizada = () => json(200, consulta({ estado: 'realizada' }))

  it('grava o registo da consulta do URL (peso com vírgula → decimal) e abre-o', async () => {
    const { calls } = stubFetch({
      'GET /api/v1/consultas/7/': realizada,
      'POST /api/v1/registos-clinicos/': () => json(201, registo({ id: 11 })),
    })
    const { wrapper, router } = await montarEcra(
      RegistoFormView,
      '/registos/novo?consulta=7',
      'veterinario',
    )
    await preencher(wrapper)

    await wrapper.find('form').trigger('submit')
    await flushPromises()

    expect(await calls[1]!.json()).toEqual({
      consulta: 7,
      diagnostico: 'Otite externa',
      tratamento: 'Gotas 2x/dia',
      observacoes: '',
      peso_kg: '12.5',
    })
    expect(router.currentRoute.value.fullPath).toBe('/registos/11')
  })

  it('um 400 põe os erros ao lado do diagnóstico e do peso', async () => {
    stubFetch({
      'GET /api/v1/consultas/7/': realizada,
      'POST /api/v1/registos-clinicos/': () =>
        problem(400, 'Os dados enviados não são válidos.', {
          diagnostico: ['Este campo não pode estar em branco.'],
          peso_kg: ['Certifque-se de que este valor seja maior ou igual a 0.01.'],
        }),
    })
    const { wrapper } = await montarEcra(
      RegistoFormView,
      '/registos/novo?consulta=7',
      'veterinario',
    )
    await wrapper.find('[name="peso_kg"]').setValue('0')

    await wrapper.find('form').trigger('submit')
    await flushPromises()

    expect(errosDe(wrapper, 'diagnostico')).toBe('Este campo não pode estar em branco.')
    expect(errosDe(wrapper, 'peso_kg')).toContain('maior ou igual a 0.01')
    expect(errosDe(wrapper, 'tratamento')).toBeUndefined()
  })

  it('numa consulta ainda marcada avisa logo e não deixa gravar', async () => {
    const { calls } = stubFetch({ 'GET /api/v1/consultas/7/': () => json(200, consulta()) })
    const { wrapper } = await montarEcra(
      RegistoFormView,
      '/registos/novo?consulta=7',
      'veterinario',
    )

    expect(wrapper.find('.aviso').text()).toContain(
      'só se escreve o registo clínico de uma consulta realizada',
    )
    expect(wrapper.find('button[type="submit"]').attributes('disabled')).toBeDefined()
    expect(calls).toHaveLength(1)
  })

  it('o 409 da API aparece como mensagem clara, com o caminho para a consulta', async () => {
    stubFetch({
      'GET /api/v1/consultas/7/': realizada,
      'POST /api/v1/registos-clinicos/': () =>
        problem(
          409,
          'A consulta está cancelada; só se escreve o registo de uma consulta realizada.',
        ),
    })
    const { wrapper } = await montarEcra(
      RegistoFormView,
      '/registos/novo?consulta=7',
      'veterinario',
    )
    await preencher(wrapper)

    await wrapper.find('form').trigger('submit')
    await flushPromises()

    const msg = wrapper.find('.geral')
    expect(msg.text()).toContain('A consulta está cancelada; só se escreve o registo')
    expect(msg.find('a').text()).toBe('Ver a consulta')
  })

  it('corrigir: começa com o que está gravado e envia um PATCH', async () => {
    const { calls } = stubFetch({
      'GET /api/v1/registos-clinicos/3/': () => json(200, registo()),
      'PATCH /api/v1/registos-clinicos/3/': () => json(200, registo({ tratamento: 'Repouso' })),
    })
    const { wrapper, router } = await montarEcra(
      RegistoFormView,
      '/registos/3/editar',
      'veterinario',
      {
        id: 3,
      },
    )
    expect((wrapper.find('[name="diagnostico"]').element as HTMLTextAreaElement).value).toBe(
      'Otite externa',
    )
    await wrapper.find('[name="tratamento"]').setValue('Repouso')

    await wrapper.find('form').trigger('submit')
    await flushPromises()

    expect(calls[1]!.method).toBe('PATCH')
    expect((await calls[1]!.json()).tratamento).toBe('Repouso')
    expect(router.currentRoute.value.fullPath).toBe('/registos/3')
  })

  it('um 403 ao corrigir mostra a recusa e não perde o que foi escrito (M3)', async () => {
    stubFetch({
      'GET /api/v1/registos-clinicos/3/': () => json(200, registo()),
      'PATCH /api/v1/registos-clinicos/3/': () =>
        problem(403, 'Não tem permissão para executar essa ação.'),
    })
    const { wrapper, router } = await montarEcra(
      RegistoFormView,
      '/registos/3/editar',
      'veterinario',
      { id: 3 },
    )
    await wrapper.find('[name="tratamento"]').setValue('Repouso')

    await wrapper.find('form').trigger('submit')
    await flushPromises()

    expect(wrapper.find('.geral').text()).toBe('Não tem permissão para isto.')
    expect((wrapper.find('[name="tratamento"]').element as HTMLTextAreaElement).value).toBe(
      'Repouso',
    )
    expect(wrapper.find('button[type="submit"]').attributes('disabled')).toBeUndefined()
    expect(router.currentRoute.value.fullPath).toBe('/registos/3/editar')
  })
})

describe('estado de erro com Retry (M3)', () => {
  it('lista: a API falha, «Tentar de novo» repete o mesmo pedido e mostra os registos', async () => {
    const { calls } = stubFetch({
      'GET /api/v1/registos-clinicos/': [() => problem(503, 'x'), () => page([registo()])],
    })
    const { wrapper } = await montarEcra(RegistosView, '/registos?consulta=7', 'veterinario')
    expect(wrapper.find('.state-error').text()).toContain('Erro no servidor (503)')
    expect(wrapper.find('table').exists()).toBe(false)

    await wrapper.find('.state-error button').trigger('click')
    await flushPromises()

    expect(calls.map((c) => c.url)).toEqual([calls[0]!.url, calls[0]!.url])
    expect(wrapper.find('.state-error').exists()).toBe(false)
    expect(wrapper.findAll('tr.registo')).toHaveLength(1)
  })

  it('formulário: sem rede não mostra campos; depois do Retry traz o que está gravado', async () => {
    stubFetch({
      'GET /api/v1/registos-clinicos/3/': [
        () => Promise.reject(new TypeError('Failed to fetch')),
        () => json(200, registo()),
      ],
    })
    const { wrapper } = await montarEcra(RegistoFormView, '/registos/3/editar', 'veterinario', {
      id: 3,
    })
    expect(wrapper.find('.state-error').text()).toContain('Não foi possível contactar o servidor.')
    expect(wrapper.find('form').exists()).toBe(false)

    await wrapper.find('.state-error button').trigger('click')
    await flushPromises()

    expect((wrapper.find('[name="diagnostico"]').element as HTMLTextAreaElement).value).toBe(
      'Otite externa',
    )
  })
})
