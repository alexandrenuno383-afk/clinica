import { afterEach, describe, expect, it, vi } from 'vitest'
import { flushPromises } from '@vue/test-utils'
import { json, page, stubFetch } from '@/__tests__/fetch-stub'
import { menuPara } from '@/menu'
import router from '@/router'
import type { Pagamento } from '@/types'
import PagamentosView from '../PagamentosView.vue'
import { montarEcra } from '@/views/consultas/__tests__/montar'

afterEach(() => vi.unstubAllGlobals())

function pagamento(extra: Partial<Pagamento> = {}): Pagamento {
  return {
    id: 4,
    consulta: 7,
    consulta_animal: 3,
    valor: '35.00',
    metodo: 'multibanco',
    estado: 'pendente',
    referencia: 'CL-1234',
    criado_em: '2030-01-10T11:00:00Z',
    pago_em: null,
    confirmado_por: null,
    ...extra,
  }
}

describe('PagamentosView', () => {
  it('o gestor confirma um pagamento pendente e a lista mostra o novo estado', async () => {
    const { calls } = stubFetch({
      'GET /api/v1/pagamentos/': [
        () => page([pagamento()]),
        () => page([pagamento({ estado: 'pago', pago_em: '2030-01-11T12:00:00Z', confirmado_por: 9 })]),
      ],
      'POST /api/v1/pagamentos/4/confirmar/': () =>
        json(200, pagamento({ estado: 'pago', pago_em: '2030-01-11T12:00:00Z', confirmado_por: 9 })),
    })
    const { wrapper } = await montarEcra(PagamentosView, '/pagamentos', 'gestor', { gestao: true })

    await wrapper.findAll('button').find((button) => button.text() === 'Confirmar')!.trigger('click')
    await flushPromises()

    expect(calls.map((request) => `${request.method} ${new URL(request.url).pathname}`)).toEqual([
      'GET /api/v1/pagamentos/',
      'POST /api/v1/pagamentos/4/confirmar/',
      'GET /api/v1/pagamentos/',
    ])
    expect(wrapper.find('tr.pagamento').text()).toContain('Pago')
    expect(wrapper.text()).toContain('Pagamento confirmado.')
  })

  it('a interface dos outros papéis não mostra ações de gestão', async () => {
    stubFetch({ 'GET /api/v1/pagamentos/': () => page([pagamento()]) })
    const { wrapper } = await montarEcra(PagamentosView, '/pagamentos', 'cliente', { gestao: true })
    expect(wrapper.text()).not.toContain('Confirmar')
    expect(wrapper.text()).not.toContain('Cancelar')
  })

  it('a rota e o item de gestão ficam reservados ao gestor', () => {
    expect(router.getRoutes().find((route) => route.name === 'pagamentos-gestao')?.meta.papeis).toEqual(['gestor'])
    expect(menuPara('gestor').map((item) => item.label)).toContain('Gerir pagamentos')
    expect(menuPara('cliente').map((item) => item.label)).not.toContain('Gerir pagamentos')
    expect(menuPara('veterinario').map((item) => item.label)).not.toContain('Gerir pagamentos')
  })
})
