import { describe, expect, it } from 'vitest'
import { mount } from '@vue/test-utils'
import { ApiError } from '@/api/client'
import StateView from '../StateView.vue'

function montar(props: InstanceType<typeof StateView>['$props']) {
  return mount(StateView, { props, slots: { default: '<ul class="dados">dados</ul>' } })
}

describe('StateView', () => {
  it('loading: mostra «A carregar…» e não os dados', () => {
    const w = montar({ loading: true, error: null })
    expect(w.find('[role="status"]').text()).toBe('A carregar…')
    expect(w.find('.dados').exists()).toBe(false)
  })

  it('error: mostra a mensagem e o Retry emite retry', async () => {
    const w = montar({ loading: false, error: new TypeError('Failed to fetch') })
    expect(w.find('[role="alert"]').text()).toContain('Não foi possível contactar o servidor.')
    await w.find('button').trigger('click')
    expect(w.emitted('retry')).toHaveLength(1)
  })

  it('error da API: usa o detail do problem+json', () => {
    const erro = new ApiError(409, { status: 409, detail: 'A consulta já foi realizada.' })
    const w = montar({ loading: false, error: erro })
    expect(w.text()).toContain('A consulta já foi realizada.')
  })

  it('empty: mostra o texto de vazio', () => {
    const w = montar({
      loading: false,
      error: null,
      empty: true,
      emptyText: 'Ainda sem consultas.',
    })
    expect(w.text()).toBe('Ainda sem consultas.')
    expect(w.find('.dados').exists()).toBe(false)
  })

  it('data: mostra o slot', () => {
    const w = montar({ loading: false, error: null, empty: false })
    expect(w.find('.dados').exists()).toBe(true)
  })
})
