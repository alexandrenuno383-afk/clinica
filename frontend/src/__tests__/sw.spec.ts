import { readFileSync } from 'node:fs'
import { beforeEach, describe, expect, it, vi } from 'vitest'

// Corre o pwa/sw.js verdadeiro, com um `self`, uma `caches` e um `fetch` de teste
const codigo = readFileSync('pwa/sw.js', 'utf8').replace("['__FICHEIROS__']", "['/assets/app.js']")

type Pedido = { url: string; method?: string; mode?: string }
const rede = vi.fn<(r: Pedido) => Promise<string>>()
const caches = {
  match: vi.fn<(url: string) => Promise<string>>(async (url) => `guardado:${url}`),
  keys: async () => ['clinica-antiga', '__VERSAO__'],
  delete: vi.fn<(nome: string) => Promise<boolean>>(async () => true),
}
const ouvintes: Record<string, (evento: unknown) => void> = {}

/** O que o SW responde; undefined = não mexe no pedido (segue para o servidor). */
function pedir(pedido: Pedido): Promise<string> | undefined {
  let resposta: Promise<string> | undefined
  ouvintes.fetch!({
    request: { method: 'GET', mode: 'cors', ...pedido },
    respondWith: (r: Promise<string>) => (resposta = r),
  })
  return resposta
}

beforeEach(() => {
  vi.clearAllMocks()
  const self = {
    location: { origin: 'http://localhost' },
    addEventListener: (nome: string, f: (e: unknown) => void) => (ouvintes[nome] = f),
  }
  new Function('self', 'caches', 'fetch', codigo)(self, caches, rede)
})

describe('service worker', () => {
  it('nunca responde pela API nem pelo admin, nem lê ou escreve na cache', () => {
    for (const url of ['/api/v1/registos-clinicos/3/', '/admin/', '/static/admin/base.css']) {
      expect(pedir({ url: `http://localhost${url}`, mode: 'navigate' })).toBeUndefined()
      expect(pedir({ url: `http://localhost${url}` })).toBeUndefined()
    }
    expect(caches.match).not.toHaveBeenCalled()
  })

  it('ignora outras origens e pedidos que não são GET', () => {
    expect(pedir({ url: 'https://fonts.googleapis.com/css2' })).toBeUndefined()
    expect(pedir({ url: 'http://localhost/assets/app.js', method: 'POST' })).toBeUndefined()
  })

  it('navegação: a rede primeiro; sem rede, o index.html guardado', async () => {
    rede.mockResolvedValueOnce('da rede')
    expect(await pedir({ url: 'http://localhost/consultas', mode: 'navigate' })).toBe('da rede')
    rede.mockRejectedValueOnce(new TypeError('Failed to fetch'))
    expect(await pedir({ url: 'http://localhost/consultas', mode: 'navigate' })).toBe(
      'guardado:/index.html',
    )
  })

  it('os ficheiros do build vêm da cache, sem ir à rede', async () => {
    expect(await pedir({ url: 'http://localhost/assets/app.js' })).toBe('guardado:/assets/app.js')
    expect(rede).not.toHaveBeenCalled()
  })

  it('ao ativar, apaga as versões antigas', async () => {
    let fim: Promise<unknown> | undefined
    ouvintes.activate!({ waitUntil: (p: Promise<unknown>) => (fim = p) })
    await fim
    expect(caches.delete.mock.calls).toEqual([['clinica-antiga']])
  })
})
