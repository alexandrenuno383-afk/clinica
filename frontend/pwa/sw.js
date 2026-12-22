/*
 * Service worker da Clínica Vet (M3, PWA).
 *
 * Guarda só o «esqueleto» da SPA (HTML, JS, CSS e ícones), para a aplicação abrir sem rede.
 * NUNCA guarda respostas de /api/: são dados clínicos, e num computador partilhado ficariam
 * no disco depois de a pessoa sair.
 *
 * O build (vite.config.ts) substitui as duas constantes: a lista dos ficheiros do dist/ e
 * um hash do seu conteúdo. Um build diferente dá um sw.js diferente, e o browser atualiza-o.
 */
const VERSAO = '__VERSAO__'
const FICHEIROS = ['__FICHEIROS__']

self.addEventListener('install', (event) => {
  // cache: 'reload' → vai ao servidor, sem passar pela cache HTTP do browser.
  // Sem skipWaiting: a versão nova só entra quando se fecham os separadores da antiga,
  // que assim continua a encontrar os seus ficheiros.
  const pedidos = FICHEIROS.map((url) => new Request(url, { cache: 'reload' }))
  event.waitUntil(caches.open(VERSAO).then((cache) => cache.addAll(pedidos)))
})

self.addEventListener('activate', (event) => {
  event.waitUntil(
    caches
      .keys()
      .then((nomes) => Promise.all(nomes.filter((n) => n !== VERSAO).map((n) => caches.delete(n)))),
  )
})

self.addEventListener('fetch', (event) => {
  const { request } = event
  const url = new URL(request.url)
  if (request.method !== 'GET' || url.origin !== self.location.origin) return
  // API, admin e estáticos do Django: o browser trata deles, como se não houvesse SW
  if (/^\/(api|admin|static)\//.test(url.pathname)) return

  if (request.mode === 'navigate') {
    // Primeiro a rede (HTML sempre atual); sem rede, o index.html guardado
    event.respondWith(fetch(request).catch(() => caches.match('/index.html')))
  } else if (FICHEIROS.includes(url.pathname)) {
    // O nome dos ficheiros de /assets/ muda com o conteúdo: a cópia guardada serve sempre
    event.respondWith(caches.match(url.pathname).then((guardado) => guardado ?? fetch(request)))
  }
})
