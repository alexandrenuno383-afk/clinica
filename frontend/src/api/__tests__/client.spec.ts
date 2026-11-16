import { describe, expect, it } from 'vitest'
import { ApiError } from '../client'

describe('ApiError (RFC 9457)', () => {
  it('usa o detail como mensagem e não tem erros por campo num 409', () => {
    const err = new ApiError(409, {
      type: 'about:blank',
      title: 'Conflict',
      status: 409,
      detail: 'O veterinário já tem uma consulta a essa hora.',
    })
    expect(err.status).toBe(409)
    expect(err.message).toBe('O veterinário já tem uma consulta a essa hora.')
    expect(err.fieldErrors).toEqual({})
  })

  it('lê os erros por campo de `errors`, incluindo os das linhas filhas', () => {
    const err = new ApiError(400, {
      title: 'Bad Request',
      status: 400,
      detail: 'Os dados enviados não são válidos.',
      errors: {
        inicio: ['A data tem de ser futura.'],
        linhas: [{}, { quantidade: ['Tem de ser ≥ 1.'] }],
        non_field_errors: 'Erro geral.',
      },
    })
    expect(err.fieldErrors).toEqual({
      inicio: ['A data tem de ser futura.'],
      'linhas.1.quantidade': ['Tem de ser ≥ 1.'],
      non_field_errors: ['Erro geral.'],
    })
  })

  it('aceita as linhas filhas como objeto indexado (o formato real do DRF)', () => {
    // POST /consultas/ com {"linhas": [{"servico": 4, "quantidade": 0}]} devolve isto:
    const err = new ApiError(400, {
      status: 400,
      errors: { linhas: { '0': { quantidade: ['Certifique-se de que este valor é ≥ 1.'] } } },
    })
    expect(err.fieldErrors).toEqual({
      'linhas.0.quantidade': ['Certifique-se de que este valor é ≥ 1.'],
    })
  })

  it('cai no title e depois no status quando falta o detail', () => {
    expect(new ApiError(404, { title: 'Not Found', status: 404 }).message).toBe('Not Found')
    expect(new ApiError(502, null).message).toBe('HTTP 502')
  })
})
