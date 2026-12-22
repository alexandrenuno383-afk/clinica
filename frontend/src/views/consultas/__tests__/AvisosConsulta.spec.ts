import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { flushPromises, mount } from '@vue/test-utils'
import { json, problem, stubFetch } from '@/__tests__/fetch-stub'
import type { Aviso } from '@/types'
import AvisosConsulta from '../AvisosConsulta.vue'

const ROTA = 'GET /api/v1/consultas/7/avisos/'

function aviso(extra: Partial<Aviso> = {}): Aviso {
  return {
    id: 1,
    tipo: 'marcada',
    inicio: '2030-01-10T10:00:00Z',
    estado: 'pendente',
    criado_em: '2029-12-01T10:00:00Z',
    enviado_em: null,
    ...extra,
  }
}
const enviado = () => json(200, [aviso({ estado: 'enviado', enviado_em: '2029-12-01T10:00:02Z' })])

async function montar() {
  const wrapper = mount(AvisosConsulta, { props: { id: 7 } })
  await flushPromises()
  return wrapper
}

async function passar(ms: number) {
  await vi.advanceTimersByTimeAsync(ms)
  await flushPromises()
}

beforeEach(() => vi.useFakeTimers({ toFake: ['setTimeout', 'clearTimeout'] }))
afterEach(() => {
  vi.useRealTimers()
  vi.unstubAllGlobals()
})

describe('AvisosConsulta', () => {
  it('pergunta enquanto está pendente e para quando o worker envia', async () => {
    const { calls } = stubFetch({ [ROTA]: [() => json(200, [aviso()]), enviado] })
    const wrapper = await montar()
    expect(wrapper.text()).toContain('a enviar…')

    await passar(2000)
    expect(wrapper.text()).toContain('enviado em')

    await passar(20_000)
    expect(calls).toHaveLength(2)
    wrapper.unmount()
  })

  it('desiste ao fim de 15 perguntas', async () => {
    const { calls } = stubFetch({ [ROTA]: () => json(200, [aviso()]) })
    const wrapper = await montar()
    for (let i = 0; i < 20; i++) await passar(2000)
    expect(calls).toHaveLength(16)
    wrapper.unmount()
  })

  it('sair do ecrã cancela a pergunta seguinte', async () => {
    const { calls } = stubFetch({ [ROTA]: () => json(200, [aviso()]) })
    const wrapper = await montar()
    wrapper.unmount()
    await passar(10_000)
    expect(calls).toHaveLength(1)
  })

  it('um erro mostra «Tentar de novo», que recupera', async () => {
    stubFetch({ [ROTA]: [() => problem(503, 'x'), enviado] })
    const wrapper = await montar()
    expect(wrapper.find('[role="alert"]').text()).toContain('Erro no servidor (503)')
    await wrapper.find('button').trigger('click')
    await flushPromises()
    expect(wrapper.text()).toContain('enviado em')
    wrapper.unmount()
  })
})
