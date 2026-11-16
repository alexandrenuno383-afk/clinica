import { ref } from 'vue'
import { ApiError, type FieldErrors } from '@/api/client'
import { mensagemDeErro } from '@/api/erros'

/**
 * Estado de erros de um formulário: `campos` vai para cada <FormField>, `geral`
 * para a mensagem por cima do botão (um 409, um 403, o non_field_errors, a API parada).
 */
export function useFormErrors() {
  const campos = ref<FieldErrors>({})
  const geral = ref<string | null>(null)

  function limpar() {
    campos.value = {}
    geral.value = null
  }

  /** Distribui um erro de um pedido pelos campos e pela mensagem geral. */
  function mostrar(e: unknown) {
    limpar()
    if (e instanceof ApiError && e.status === 400) {
      const { non_field_errors: gerais, ...porCampo } = e.fieldErrors
      campos.value = porCampo
      geral.value = gerais?.join(' ') ?? 'Corrija os campos assinalados.'
      return
    }
    geral.value = mensagemDeErro(e)
  }

  return { campos, geral, limpar, mostrar }
}
