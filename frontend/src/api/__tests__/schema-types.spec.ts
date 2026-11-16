import { describe, expect, it } from 'vitest'
import { api } from '../client'
import type { Consulta } from '@/types'

// Testes de tipos: quem os verifica é o `npm run type-check` (vue-tsc). Se algum
// destes pedidos passar a compilar, o @ts-expect-error fica a mais e o type-check falha;
// se o tipo de um campo mudar no schema.yaml (e se regenerar o schema.d.ts), também.
// A função nunca é chamada: não há pedidos de rede.
function invalidRequests(consulta: Consulta) {
  // @ts-expect-error 'serach' não é um parâmetro de query de /api/v1/consultas/
  api.GET('/api/v1/consultas/', { params: { query: { serach: 'x' } } })
  // @ts-expect-error page é integer no schema
  api.GET('/api/v1/consultas/', { params: { query: { page: 'dois' } } })
  // @ts-expect-error o caminho não existe no schema
  api.GET('/api/v1/marcacoes/', {})
  // @ts-expect-error uma consulta nova tem de ter linhas
  api.POST('/api/v1/consultas/', { body: { animal: 1, veterinario: 1, inicio: '' } })
  // @ts-expect-error total é decimal (string), não number
  const total: number = consulta.total
  return total
}

describe('cliente tipado (openapi-fetch)', () => {
  it('rejeita pedidos inválidos em tempo de compilação', () => {
    expect(invalidRequests).toBeTypeOf('function')
  })
})
