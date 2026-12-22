import { flushPromises, mount } from '@vue/test-utils'
import { createPinia, setActivePinia } from 'pinia'
import type { Component } from 'vue'
import { createMemoryHistory, createRouter } from 'vue-router'
import { useAuthStore } from '@/stores/auth'
import type { Consulta, Papel } from '@/types'

const vazio = { render: () => null }

/** Monta um ecrã com o router (rotas reais por nome) e a sessão de um papel. */
export async function montarEcra(
  componente: Component,
  url: string,
  papel: Papel,
  props: Record<string, unknown> = {},
) {
  const pinia = createPinia()
  setActivePinia(pinia)
  const auth = useAuthStore()
  auth.access = 'A1'
  auth.user = { id: 1, username: papel, nome: papel, papel, groups: [] }

  const router = createRouter({
    history: createMemoryHistory(),
    routes: [
      { path: '/consultas', name: 'consultas', component: vazio },
      { path: '/animais', name: 'animais', component: vazio },
      { path: '/animais/novo', name: 'animal-novo', component: vazio },
      { path: '/animais/:id', name: 'animal', component: vazio },
      { path: '/animais/:id/editar', name: 'animal-editar', component: vazio },
      { path: '/servicos', name: 'servicos', component: vazio },
      { path: '/servicos/:id', name: 'servico', component: vazio },
      { path: '/veterinarios', name: 'veterinarios', component: vazio },
      { path: '/veterinarios/:id', name: 'veterinario', component: vazio },
      { path: '/consultas/nova', name: 'consulta-nova', component: vazio },
      { path: '/consultas/:id', name: 'consulta', component: vazio },
      { path: '/pagamentos', name: 'pagamentos', component: vazio },
      { path: '/registos', name: 'registos', component: vazio },
      { path: '/registos/novo', name: 'registo-novo', component: vazio },
      { path: '/registos/:id', name: 'registo', component: vazio },
      { path: '/registos/:id/editar', name: 'registo-editar', component: vazio },
      { path: '/horarios', name: 'horarios', component: vazio },
      { path: '/horarios/novo', name: 'horario-novo', component: vazio },
      { path: '/horarios/:id/editar', name: 'horario-editar', component: vazio },
    ],
  })
  await router.push(url)
  const wrapper = mount(componente, {
    props,
    // Os avisos fazem os seus próprios pedidos: têm testes à parte (AvisosConsulta.spec.ts)
    global: { plugins: [pinia, router], stubs: { AvisosConsulta: true } },
  })
  await flushPromises()
  return { wrapper, router }
}

/** Uma consulta como a API a devolve. */
export function consulta(extra: Partial<Consulta> = {}): Consulta {
  return {
    id: 7,
    animal: 3,
    animal_nome: 'Rex',
    veterinario: 2,
    veterinario_nome: 'Dra. Ana',
    inicio: '2030-01-10T10:00:00Z',
    motivo: 'Vacina',
    estado: 'marcada',
    pagamento_estado: null,
    linhas: [
      {
        id: 1,
        consulta: 7,
        servico: 4,
        servico_nome: 'Vacinação',
        quantidade: 1,
        preco_unitario: '35.00',
        subtotal: '35.00',
      },
    ],
    total: '35.00',
    criada_por: 1,
    criado_em: '2029-12-01T10:00:00Z',
    atualizado_em: '2029-12-01T10:00:00Z',
    ...extra,
  }
}
