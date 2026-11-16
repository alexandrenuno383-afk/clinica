import { ApiError } from './client'

/** Mensagem para mostrar ao utilizador a partir de qualquer erro de um pedido. */
export function mensagemDeErro(e: unknown): string {
  if (e instanceof ApiError) {
    if (e.status === 403) return 'Não tem permissão para isto.'
    if (e.status === 404) return 'Não encontrado (não existe ou não tem acesso).'
    if (e.status >= 500) return `Erro no servidor (${e.status}). Tente de novo.`
    return e.message
  }
  // fetch rejeita com TypeError quando a API não responde (parada, sem rede, CORS)
  if (e instanceof TypeError) return 'Não foi possível contactar o servidor.'
  return e instanceof Error ? e.message : String(e)
}
