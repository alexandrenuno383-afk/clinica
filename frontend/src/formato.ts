import type { ConsultaEstado, EspecieAnimal } from '@/types'

const DATA_HORA = new Intl.DateTimeFormat('pt-PT', { dateStyle: 'short', timeStyle: 'short' })
const EUROS = new Intl.NumberFormat('pt-PT', { style: 'currency', currency: 'EUR' })

/** "2026-11-20T10:00:00Z" → "20/11/2026, 10:00" (na hora local do browser). */
export function dataHora(iso: string): string {
  return DATA_HORA.format(new Date(iso))
}

/** Decimal do DRF ("35.00") → "35,00 €". Só para mostrar: os totais vêm calculados da API. */
export function euros(decimal: string): string {
  return EUROS.format(Number(decimal))
}

export const ESTADOS_CONSULTA: Record<ConsultaEstado, string> = {
  marcada: 'Marcada',
  realizada: 'Realizada',
  cancelada: 'Cancelada',
}

/** Nome legível da espécie (a API devolve o código: "cao" → "Cão"). */
export const ESPECIES: Record<EspecieAnimal, string> = {
  cao: 'Cão',
  gato: 'Gato',
  ave: 'Ave',
  roedor: 'Roedor',
  reptil: 'Réptil',
  outro: 'Outro',
}

/** O estado do URL só se usa se for um dos do enum gerado (senão, sem filtro). */
export function estadoConsulta(valor: string): ConsultaEstado | undefined {
  return valor in ESTADOS_CONSULTA ? (valor as ConsultaEstado) : undefined
}

/** <input type="datetime-local"> ("2026-11-20T10:00", hora local) → ISO 8601 em UTC. */
export function localParaIso(valor: string): string {
  return new Date(valor).toISOString()
}

/** Percorre as páginas de uma lista do DRF (para os <select>: listas pequenas). */
export async function todasAsPaginas<T>(
  pagina: (page: number) => Promise<{ results: T[]; next?: string | null }>,
): Promise<T[]> {
  const todos: T[] = []
  for (let page = 1; ; page++) {
    const resultado = await pagina(page)
    todos.push(...resultado.results)
    if (!resultado.next) return todos
  }
}
