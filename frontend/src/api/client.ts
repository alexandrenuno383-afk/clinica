import createClient from 'openapi-fetch'
import type { paths } from './schema'

/** Origem da API; vazio = a mesma origem da SPA (produção atrás do Nginx). */
export const API_URL = import.meta.env.VITE_API_URL ?? ''

/** Erros de validação por campo: {"inicio": ["Fora do horário do veterinário."]}. */
export type FieldErrors = Record<string, string[]>

/**
 * Erro de um pedido à API. A API responde sempre em RFC 9457 (problem+json):
 *   {"type": "about:blank", "title": "Conflict", "status": 409, "detail": "...",
 *    "errors": {"campo": ["msg"]}}   ← `errors` só nos 400
 * O corpo do erro não está no schema OpenAPI, por isso lê-se como `unknown`
 * e com verificações, sem inventar um tipo à mão.
 */
export class ApiError extends Error {
  readonly status: number
  readonly body: unknown

  constructor(status: number, body: unknown) {
    super(messageFrom(status, body))
    this.name = 'ApiError'
    this.status = status
    this.body = body
  }

  /**
   * Erros por campo (`errors` do problem+json); vazio se não houver. As linhas
   * filhas vêm em lista: {"linhas": [{}, {"servico": ["..."]}]} → "linhas.1.servico".
   */
  get fieldErrors(): FieldErrors {
    if (!isObject(this.body) || !isObject(this.body.errors)) return {}
    return flatten(this.body.errors, '')
  }
}

function isObject(value: unknown): value is Record<string, unknown> {
  return typeof value === 'object' && value !== null && !Array.isArray(value)
}

function flatten(value: Record<string, unknown>, prefix: string): FieldErrors {
  const errors: FieldErrors = {}
  for (const [key, inner] of Object.entries(value)) {
    const field = prefix + key
    if (typeof inner === 'string') errors[field] = [inner]
    else if (Array.isArray(inner) && inner.every((m) => typeof m === 'string')) {
      if (inner.length) errors[field] = inner as string[]
    } else if (Array.isArray(inner)) {
      // Lista de objetos (uma entrada por linha filha, {} nas linhas sem erros)
      inner.forEach((item, i) => {
        if (isObject(item)) Object.assign(errors, flatten(item, `${field}.${i}.`))
      })
    } else if (isObject(inner)) Object.assign(errors, flatten(inner, `${field}.`))
  }
  return errors
}

function messageFrom(status: number, body: unknown): string {
  if (isObject(body)) {
    if (typeof body.detail === 'string' && body.detail) return body.detail
    if (typeof body.title === 'string' && body.title) return body.title
  }
  if (typeof body === 'string' && body) return body
  return `HTTP ${status}`
}

/**
 * Cliente tipado a partir do schema OpenAPI: o caminho, os parâmetros e o corpo
 * de cada pedido são verificados pelo TypeScript contra src/api/schema.d.ts.
 */
export const api = createClient<paths>({
  baseUrl: API_URL,
  headers: { Accept: 'application/json' },
  // globalThis.fetch lido a cada pedido (e não no arranque) para os testes o poderem substituir.
  fetch: (request) => globalThis.fetch(request),
})

/**
 * Ligação entre o cliente e a store de autenticação, sem imports circulares:
 * a store preenche getAccess/refresh e o main.ts preenche onExpired.
 */
export const authHooks = {
  /** Access token atual (só em memória), ou null. */
  getAccess: (): string | null => null,
  /** Renova o access com o refresh guardado; true se conseguiu. */
  refresh: async (): Promise<boolean> => false,
  /** A sessão acabou (a renovação falhou): logout e ir para /login. */
  onExpired: (): void => {},
}

// Login, renovação e registo não levam Bearer nem tentam renovar a um 401.
const AUTH_LIVRE = ['/api/v1/auth/token/', '/api/v1/auth/token/refresh/', '/api/v1/auth/registo/']
const isAuthEndpoint = (request: Request) => AUTH_LIVRE.includes(new URL(request.url).pathname)

// Cópia de cada pedido antes de seguir: o corpo de um Request só se lê uma vez,
// e para o repetir depois de um 401 é preciso um ainda por ler.
const originals = new WeakMap<Request, Request>()

api.use({
  onRequest({ request }) {
    const access = authHooks.getAccess()
    if (access && !isAuthEndpoint(request)) {
      request.headers.set('Authorization', `Bearer ${access}`)
    }
    originals.set(request, request.clone())
    return request
  },

  async onResponse({ request, response }) {
    if (response.status !== 401 || isAuthEndpoint(request)) return undefined
    const original = originals.get(request)
    if (!original) return undefined

    // Renova UMA vez. Se falhar, a sessão acabou e quem chamou recebe o 401 original.
    if (!(await authHooks.refresh())) {
      authHooks.onExpired()
      return undefined
    }
    // Repete com o access novo. Vai direto ao fetch (não passa por este middleware),
    // por isso um segundo 401 já não volta a renovar: não há ciclos.
    const retry = new Request(original)
    retry.headers.set('Authorization', `Bearer ${authHooks.getAccess()}`)
    return globalThis.fetch(retry)
  },
})

/**
 * Devolve `data` de uma resposta do openapi-fetch ou lança ApiError com o
 * status e o corpo do erro (o openapi-fetch não lança sozinho em 4xx/5xx).
 */
export async function unwrap<T>(
  request: Promise<{ data?: T; error?: unknown; response: Response }>,
): Promise<T> {
  const { data, error, response } = await request
  if (!response.ok) throw new ApiError(response.status, error ?? null)
  return data as T
}
