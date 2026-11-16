import { vi } from 'vitest'

type Handler = (request: Request) => Response | Promise<Response>

export function json(status: number, body: unknown): Response {
  return new Response(JSON.stringify(body), {
    status,
    headers: { 'Content-Type': status >= 400 ? 'application/problem+json' : 'application/json' },
  })
}

/** Corpo de um erro RFC 9457 como o da API (com `errors` nos 400). */
export function problem(status: number, detail: string, errors?: Record<string, unknown>) {
  return json(status, { type: 'about:blank', title: 'Erro', status, detail, errors })
}

/** Página do DRF com os resultados dados. */
export function page<T>(results: T[], next: string | null = null) {
  return json(200, { count: results.length, next, previous: null, results })
}

/**
 * Substitui o fetch global (vi.stubGlobal). As rotas são "MÉTODO /caminho/"; uma
 * lista de handlers responde por ordem (1.ª chamada, 2.ª chamada…). Um pedido
 * sem rota falha o teste. `calls` guarda os Request que chegaram ao "servidor".
 */
export function stubFetch(routes: Record<string, Handler | Handler[]>) {
  const calls: Request[] = []
  const fetchMock = vi.fn<(request: Request) => Promise<Response>>(async (request) => {
    calls.push(request)
    const key = `${request.method} ${new URL(request.url).pathname}`
    const route = routes[key]
    const handler = Array.isArray(route) ? route.shift() : route
    if (!handler) throw new Error(`Pedido inesperado: ${key}`)
    return handler(request)
  })
  vi.stubGlobal('fetch', fetchMock)
  return { fetchMock, calls }
}
