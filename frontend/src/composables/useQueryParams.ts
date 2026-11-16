import { useRoute, useRouter, type LocationQueryRaw } from 'vue-router'

type Valor = string | number | null | undefined

/**
 * A pesquisa, os filtros e a página vivem no URL (?search=…&estado=…&page=2):
 * F5, voltar atrás e partilhar o link mantêm o ecrã. Ler dentro de um useFetch
 * faz o pedido repetir sozinho quando o URL muda.
 */
export function useQueryParams() {
  const route = useRoute()
  const router = useRouter()

  /** Primeiro valor do parâmetro como texto ('' se não existir). */
  function texto(nome: string): string {
    const v = route.query[nome]
    const primeiro = Array.isArray(v) ? v[0] : v
    return primeiro ?? ''
  }

  /** Inteiro positivo do parâmetro, ou `omissao` (ex.: ?page=abc → 1). */
  function inteiro(nome: string, omissao = 1): number {
    const n = Number(texto(nome))
    return Number.isInteger(n) && n > 0 ? n : omissao
  }

  /** Inteiro opcional (um id de filtro): undefined se não houver. */
  function id(nome: string): number | undefined {
    const n = inteiro(nome, 0)
    return n || undefined
  }

  /**
   * Muda parâmetros do URL (vazio ou null apaga-o). Mudar um filtro volta à página 1;
   * mudar só a página não mexe no resto.
   */
  function mudar(alteracoes: Record<string, Valor>) {
    const query: LocationQueryRaw = { ...route.query }
    for (const [nome, valor] of Object.entries(alteracoes)) {
      if (valor === null || valor === undefined || valor === '') delete query[nome]
      else query[nome] = String(valor)
    }
    if (!('page' in alteracoes)) delete query.page
    if (query.page === '1') delete query.page
    return router.push({ query })
  }

  return { texto, inteiro, id, mudar }
}
