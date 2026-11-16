<script setup lang="ts">
import { computed, ref } from 'vue'
import { useRouter } from 'vue-router'
import { api, unwrap } from '@/api/client'
import FormField from '@/components/FormField.vue'
import StateView from '@/components/StateView.vue'
import { useFetch } from '@/composables/useFetch'
import { useFormErrors } from '@/composables/useFormErrors'
import { euros, localParaIso, todasAsPaginas } from '@/formato'
import { useAuthStore } from '@/stores/auth'
import type { ConsultaCriar } from '@/types'

const router = useRouter()
const auth = useAuthStore()

// Opções dos <select>: os animais que o utilizador pode escolher (o cliente só
// recebe os seus; o gestor todos), os veterinários e os serviços ativos.
const opcoes = useFetch(async () => {
  const [animais, veterinarios, servicos] = await Promise.all([
    todasAsPaginas((page) =>
      unwrap(api.GET('/api/v1/animais/', { params: { query: { arquivado: false, page } } })),
    ),
    todasAsPaginas((page) =>
      unwrap(api.GET('/api/v1/veterinarios/', { params: { query: { ativo: true, page } } })),
    ),
    todasAsPaginas((page) =>
      unwrap(api.GET('/api/v1/servicos/', { params: { query: { ativo: true, page } } })),
    ),
  ])
  return { animais, veterinarios, servicos }
})

interface Linha {
  chave: number
  servico: number | null
  quantidade: number
}

let proximaChave = 0
const novaLinha = (): Linha => ({ chave: proximaChave++, servico: null, quantidade: 1 })

const animal = ref<number | null>(null)
const veterinario = ref<number | null>(null)
const inicio = ref('')
const motivo = ref('')
const linhas = ref<Linha[]>([novaLinha()])

function removerLinha(chave: number) {
  linhas.value = linhas.value.filter((l) => l.chave !== chave)
}

// Só para mostrar: o total que conta é o que a API calcula com os preços do momento.
const totalEstimado = computed(() => {
  const precos = new Map((opcoes.data.value?.servicos ?? []).map((s) => [s.id, Number(s.preco)]))
  const soma = linhas.value.reduce(
    (total, l) => total + (l.servico === null ? 0 : (precos.get(l.servico) ?? 0) * l.quantidade),
    0,
  )
  return euros(soma.toFixed(2))
})

const { campos, geral, limpar, mostrar } = useFormErrors()
const aEnviar = ref(false)

/** Verificações que o tipo exige antes de enviar; o resto (horário, datas…) valida a API. */
function validar(): ConsultaCriar | null {
  limpar()
  const erros: Record<string, string[]> = {}
  if (animal.value === null) erros.animal = ['Escolha o animal.']
  if (veterinario.value === null) erros.veterinario = ['Escolha o veterinário.']
  if (!inicio.value) erros.inicio = ['Escolha a data e a hora.']
  if (!linhas.value.length) erros.linhas = ['Junte pelo menos um serviço.']
  linhas.value.forEach((l, i) => {
    if (l.servico === null) erros[`linhas.${i}.servico`] = ['Escolha o serviço.']
  })
  if (Object.keys(erros).length) {
    campos.value = erros
    geral.value = 'Corrija os campos assinalados.'
    return null
  }
  return {
    animal: animal.value!,
    veterinario: veterinario.value!,
    inicio: localParaIso(inicio.value),
    motivo: motivo.value,
    linhas: linhas.value.map((l) => ({ servico: l.servico!, quantidade: l.quantidade })),
  }
}

async function submeter() {
  const corpo = validar()
  if (!corpo) return
  aEnviar.value = true
  try {
    // Uma só chamada: a API cria a consulta e as linhas na mesma transação
    const consulta = await unwrap(api.POST('/api/v1/consultas/', { body: corpo }))
    await router.push({ name: 'consulta', params: { id: consulta.id } })
  } catch (e) {
    // 400 → cada erro ao lado do seu campo (incluindo linhas.N.servico);
    // 409 → horário já ocupado (mensagem geral, com o detail da API)
    mostrar(e)
  } finally {
    aEnviar.value = false
  }
}
</script>

<template>
  <h1>Nova consulta</h1>

  <StateView
    :loading="opcoes.loading.value"
    :error="opcoes.error.value"
    :empty="opcoes.data.value?.animais.length === 0"
    :empty-text="
      auth.isCliente
        ? 'Ainda não tem animais registados: registe um primeiro em «Os meus animais».'
        : 'Não há animais registados.'
    "
    @retry="opcoes.reload"
  >
    <form v-if="opcoes.data.value" class="form" novalidate @submit.prevent="submeter">
      <FormField label="Animal" :errors="campos.animal" v-slot="{ id, describedBy }">
        <select :id="id" v-model="animal" name="animal" :aria-describedby="describedBy">
          <option :value="null" disabled>Escolha…</option>
          <option v-for="a in opcoes.data.value.animais" :key="a.id" :value="a.id">
            {{ a.nome }}<template v-if="auth.isGestor"> ({{ a.dono_nome }})</template>
          </option>
        </select>
      </FormField>

      <FormField label="Veterinário" :errors="campos.veterinario" v-slot="{ id, describedBy }">
        <select :id="id" v-model="veterinario" name="veterinario" :aria-describedby="describedBy">
          <option :value="null" disabled>Escolha…</option>
          <option v-for="v in opcoes.data.value.veterinarios" :key="v.id" :value="v.id">
            {{ v.nome }}
          </option>
        </select>
      </FormField>

      <FormField label="Data e hora" :errors="campos.inicio" v-slot="{ id, describedBy }">
        <input
          :id="id"
          v-model="inicio"
          name="inicio"
          type="datetime-local"
          step="1800"
          :aria-describedby="describedBy"
        />
      </FormField>

      <FormField label="Motivo (opcional)" :errors="campos.motivo" v-slot="{ id, describedBy }">
        <input
          :id="id"
          v-model.trim="motivo"
          name="motivo"
          maxlength="255"
          :aria-describedby="describedBy"
        />
      </FormField>

      <fieldset class="linhas">
        <legend>Serviços</legend>
        <div v-for="(linha, i) in linhas" :key="linha.chave" class="linha">
          <FormField
            label="Serviço"
            :errors="campos[`linhas.${i}.servico`]"
            v-slot="{ id, describedBy }"
          >
            <select
              :id="id"
              v-model="linha.servico"
              :name="`linhas.${i}.servico`"
              :aria-describedby="describedBy"
            >
              <option :value="null" disabled>Escolha…</option>
              <option v-for="s in opcoes.data.value.servicos" :key="s.id" :value="s.id">
                {{ s.nome }} — {{ euros(s.preco) }}
              </option>
            </select>
          </FormField>
          <FormField
            label="Quantidade"
            :errors="campos[`linhas.${i}.quantidade`]"
            v-slot="{ id, describedBy }"
          >
            <input
              :id="id"
              v-model.number="linha.quantidade"
              :name="`linhas.${i}.quantidade`"
              type="number"
              min="1"
              step="1"
              :aria-describedby="describedBy"
            />
          </FormField>
          <button type="button" class="remover" @click="removerLinha(linha.chave)">Remover</button>
        </div>
        <p v-for="msg in campos.linhas ?? []" :key="msg" class="error" role="alert">{{ msg }}</p>
        <button type="button" class="juntar" @click="linhas.push(novaLinha())">+ Serviço</button>
      </fieldset>

      <p>
        Total estimado: <strong>{{ totalEstimado }}</strong>
      </p>
      <p v-if="geral" class="error geral" role="alert">{{ geral }}</p>
      <button type="submit" :disabled="aEnviar">
        {{ aEnviar ? 'A marcar…' : 'Marcar consulta' }}
      </button>
    </form>
  </StateView>
</template>

<style scoped>
.linhas {
  border: 1px solid #ddd;
  border-radius: 6px;
}

.linha {
  display: flex;
  flex-wrap: wrap;
  gap: 0.75rem;
  align-items: end;
}

.remover {
  margin-bottom: 0.75rem;
}
</style>
