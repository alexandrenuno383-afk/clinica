import { ref, shallowRef, watchEffect, type Ref } from 'vue'

/**
 * Corre `fetcher` e expõe loading/error/data. Reexecuta sozinho (watchEffect)
 * quando muda algum valor reativo lido de forma síncrona dentro do fetcher
 * (ex.: route.query.search ao montar os parâmetros). `reload` é o Retry.
 */
export function useFetch<T>(fetcher: () => Promise<T>) {
  const data = shallowRef<T | null>(null) as Ref<T | null>
  const error = shallowRef<unknown>(null)
  const loading = ref(false)
  // Só a resposta do pedido mais recente conta (pesquisas rápidas chegam fora de ordem).
  let latest = 0

  async function run() {
    const id = ++latest
    loading.value = true
    error.value = null
    try {
      const result = await fetcher()
      if (id === latest) data.value = result
    } catch (e) {
      if (id === latest) {
        data.value = null
        error.value = e
      }
    } finally {
      if (id === latest) loading.value = false
    }
  }

  watchEffect(run)

  return { data, error, loading, reload: run }
}
