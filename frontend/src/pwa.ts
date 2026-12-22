import { readonly, ref, shallowRef } from 'vue'

/** O evento do Chrome/Edge que permite instalar a partir de um botão (não está no lib.dom). */
interface PedidoInstalacao extends Event {
  prompt(): Promise<unknown>
}

const _online = ref(navigator.onLine)
const pedido = shallowRef<PedidoInstalacao | null>(null)

export const online = readonly(_online)
/** Só há valor quando o browser deixa instalar e a aplicação ainda não está instalada. */
export const instalacao = readonly(pedido)

export async function instalar() {
  const evento = pedido.value
  pedido.value = null // cada evento só serve uma vez; se for recusado, o browser manda outro
  await evento?.prompt()
}

/** Chamar no arranque, antes de montar: o beforeinstallprompt pode chegar muito cedo. */
export function iniciarPwa() {
  window.addEventListener('online', () => (_online.value = true))
  window.addEventListener('offline', () => (_online.value = false))
  window.addEventListener('beforeinstallprompt', (e) => {
    e.preventDefault()
    pedido.value = e as PedidoInstalacao
  })
  window.addEventListener('appinstalled', () => (pedido.value = null))

  // Só no build: em dev o Vite serve os módulos um a um e um service worker atrapalha.
  // Falhar aqui (ex.: HTTP sem ser localhost) só tira o modo offline
  if (import.meta.env.PROD && 'serviceWorker' in navigator) {
    navigator.serviceWorker.register('/sw.js').catch((e) => console.warn('Sem modo offline:', e))
  }
}
