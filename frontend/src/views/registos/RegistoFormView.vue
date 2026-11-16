<script setup lang="ts">
import { computed, ref, watch } from 'vue'
import { useRouter } from 'vue-router'
import { api, ApiError, unwrap } from '@/api/client'
import FormField from '@/components/FormField.vue'
import StateView from '@/components/StateView.vue'
import { useFetch } from '@/composables/useFetch'
import { useFormErrors } from '@/composables/useFormErrors'
import { useQueryParams } from '@/composables/useQueryParams'
import { ESTADOS_CONSULTA } from '@/formato'
import type { ConsultaEstado, RegistoClinicoEscrita } from '@/types'

/**
 * Escrever (/registos/novo?consulta=7) ou corrigir (/registos/3/editar) um registo
 * clínico. Só o veterinário da consulta, e só numa consulta realizada: a interface
 * avisa logo, e a API recusa na mesma (403 / 409), o que também se mostra.
 */
const props = defineProps<{ id?: number }>()
const router = useRouter()
const q = useQueryParams()
const editar = computed(() => props.id !== undefined)

const contexto = useFetch(async () => {
  if (props.id !== undefined) {
    const registo = await unwrap(
      api.GET('/api/v1/registos-clinicos/{id}/', { params: { path: { id: props.id } } }),
    )
    // Um registo só existe em consultas realizadas
    const estado: ConsultaEstado = 'realizada'
    return { consulta: registo.consulta, animal: registo.animal_nome, estado, registo }
  }
  const id = q.id('consulta')
  if (!id) throw new Error('Abra o formulário a partir do detalhe de uma consulta realizada.')
  const c = await unwrap(api.GET('/api/v1/consultas/{id}/', { params: { path: { id } } }))
  return { consulta: c.id, animal: c.animal_nome, estado: c.estado, registo: null }
})

const diagnostico = ref('')
const tratamento = ref('')
const peso = ref('')
const observacoes = ref('')

// Ao corrigir, o formulário começa com o que está gravado
watch(contexto.data, (ctx) => {
  if (!ctx?.registo) return
  diagnostico.value = ctx.registo.diagnostico
  tratamento.value = ctx.registo.tratamento
  peso.value = ctx.registo.peso_kg
  observacoes.value = ctx.registo.observacoes ?? ''
})

const naoRealizada = computed(
  () => !!contexto.data.value && contexto.data.value.estado !== 'realizada',
)

const { campos, geral, mostrar, limpar } = useFormErrors()
const conflito = ref(false)
const aEnviar = ref(false)

async function submeter() {
  const ctx = contexto.data.value
  if (!ctx) return
  limpar()
  conflito.value = false
  aEnviar.value = true
  const corpo: Omit<RegistoClinicoEscrita, 'consulta'> = {
    diagnostico: diagnostico.value,
    tratamento: tratamento.value,
    observacoes: observacoes.value,
    // "4,5" (vírgula, como se escreve em PT) → "4.5" (o decimal que a API espera)
    peso_kg: peso.value.replace(',', '.'),
  }
  try {
    const registo =
      props.id !== undefined
        ? await unwrap(
            api.PATCH('/api/v1/registos-clinicos/{id}/', {
              params: { path: { id: props.id } },
              body: corpo,
            }),
          )
        : await unwrap(
            api.POST('/api/v1/registos-clinicos/', { body: { ...corpo, consulta: ctx.consulta } }),
          )
    await router.push({ name: 'registo', params: { id: registo.id } })
  } catch (e) {
    // 400 → ao lado de cada campo; 409 → a consulta não está realizada (mensagem da API)
    mostrar(e)
    conflito.value = e instanceof ApiError && e.status === 409
  } finally {
    aEnviar.value = false
  }
}
</script>

<template>
  <h1>{{ editar ? 'Corrigir registo clínico' : 'Novo registo clínico' }}</h1>

  <StateView
    :loading="contexto.loading.value"
    :error="contexto.error.value"
    @retry="contexto.reload"
  >
    <template v-if="contexto.data.value">
      <p>
        Consulta
        <RouterLink :to="{ name: 'consulta', params: { id: contexto.data.value.consulta } }">
          #{{ contexto.data.value.consulta }}
        </RouterLink>
        de <strong>{{ contexto.data.value.animal }}</strong>
      </p>

      <div v-if="naoRealizada" class="aviso" role="alert">
        A consulta está
        <strong>{{ ESTADOS_CONSULTA[contexto.data.value.estado].toLowerCase() }}</strong
        >: só se escreve o registo clínico de uma consulta realizada. Marque-a primeiro como
        realizada no detalhe da consulta.
      </div>

      <form class="form" novalidate @submit.prevent="submeter">
        <FormField label="Diagnóstico" :errors="campos.diagnostico" v-slot="{ id, describedBy }">
          <textarea
            :id="id"
            v-model.trim="diagnostico"
            name="diagnostico"
            rows="3"
            :aria-describedby="describedBy"
          />
        </FormField>
        <FormField label="Tratamento" :errors="campos.tratamento" v-slot="{ id, describedBy }">
          <textarea
            :id="id"
            v-model.trim="tratamento"
            name="tratamento"
            rows="3"
            :aria-describedby="describedBy"
          />
        </FormField>
        <FormField label="Peso (kg)" :errors="campos.peso_kg" v-slot="{ id, describedBy }">
          <input
            :id="id"
            v-model.trim="peso"
            name="peso_kg"
            inputmode="decimal"
            placeholder="ex.: 12,5"
            :aria-describedby="describedBy"
          />
        </FormField>
        <FormField
          label="Observações (opcional)"
          :errors="campos.observacoes"
          v-slot="{ id, describedBy }"
        >
          <textarea
            :id="id"
            v-model.trim="observacoes"
            name="observacoes"
            rows="2"
            :aria-describedby="describedBy"
          />
        </FormField>

        <p v-if="geral" class="error geral" role="alert">
          {{ geral }}
          <template v-if="conflito">
            <RouterLink :to="{ name: 'consulta', params: { id: contexto.data.value.consulta } }">
              Ver a consulta
            </RouterLink>
          </template>
        </p>
        <button type="submit" :disabled="aEnviar || naoRealizada">
          {{ aEnviar ? 'A gravar…' : editar ? 'Gravar correção' : 'Gravar registo' }}
        </button>
      </form>
    </template>
  </StateView>
</template>

<style scoped>
.aviso {
  padding: 0.75rem;
  border: 1px solid #c77700;
  border-radius: 6px;
  background: #fff6e5;
  margin-bottom: 1rem;
}
</style>
