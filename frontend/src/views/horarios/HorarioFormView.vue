<script setup lang="ts">
import { ref, watch } from 'vue'
import { useRouter } from 'vue-router'
import { api, unwrap } from '@/api/client'
import FormField from '@/components/FormField.vue'
import StateView from '@/components/StateView.vue'
import { useFetch } from '@/composables/useFetch'
import { useFormErrors } from '@/composables/useFormErrors'
import { todasAsPaginas } from '@/formato'
import { useAuthStore } from '@/stores/auth'
import type { DiaSemana, Veterinario } from '@/types'

const dias: { id: DiaSemana; nome: string }[] = [
  { id: 0, nome: 'Segunda-feira' },
  { id: 1, nome: 'Terça-feira' },
  { id: 2, nome: 'Quarta-feira' },
  { id: 3, nome: 'Quinta-feira' },
  { id: 4, nome: 'Sexta-feira' },
  { id: 5, nome: 'Sábado' },
  { id: 6, nome: 'Domingo' },
]
const props = defineProps<{ id?: number }>()
const router = useRouter()
const auth = useAuthStore()
const horarioAtual = useFetch(async () => {
  if (props.id === undefined) return null
  return unwrap(api.GET('/api/v1/horarios/{id}/', { params: { path: { id: props.id } } }))
})
const veterinarios = useFetch(async () => {
  if (!auth.isGestor) return []
  return todasAsPaginas<Veterinario>((page) =>
    unwrap(api.GET('/api/v1/veterinarios/', { params: { query: { ativo: true, page } } })),
  )
})

const veterinario = ref('')
const dia = ref<DiaSemana>(0)
const inicio = ref('09:00')
const fim = ref('17:00')
const ativo = ref(true)
const { campos, geral, limpar, mostrar } = useFormErrors()
const aEnviar = ref(false)

function recarregar() {
  horarioAtual.reload()
  veterinarios.reload()
}

watch(horarioAtual.data, (horario) => {
  if (!horario) return
  veterinario.value = String(horario.veterinario)
  dia.value = horario.dia_semana
  inicio.value = horario.hora_inicio.slice(0, 5)
  fim.value = horario.hora_fim.slice(0, 5)
  ativo.value = horario.ativo ?? true
})

async function submeter() {
  limpar()
  aEnviar.value = true
  const corpo = {
    dia_semana: dia.value,
    hora_inicio: inicio.value,
    hora_fim: fim.value,
    ativo: ativo.value,
    ...(auth.isGestor && veterinario.value ? { veterinario: Number(veterinario.value) } : {}),
  }
  try {
    if (props.id === undefined) await unwrap(api.POST('/api/v1/horarios/', { body: corpo }))
    else
      await unwrap(
        api.PATCH('/api/v1/horarios/{id}/', { params: { path: { id: props.id } }, body: corpo }),
      )
    await router.push({ name: 'horarios' })
  } catch (e) {
    mostrar(e)
  } finally {
    aEnviar.value = false
  }
}
</script>

<template>
  <h1>{{ props.id === undefined ? 'Novo horário' : 'Editar horário' }}</h1>
  <StateView
    :loading="horarioAtual.loading.value || veterinarios.loading.value"
    :error="horarioAtual.error.value || veterinarios.error.value"
    @retry="recarregar"
  >
    <form class="form" novalidate @submit.prevent="submeter">
      <FormField
        v-if="auth.isGestor"
        label="Veterinário"
        :errors="campos.veterinario"
        v-slot="{ id, describedBy }"
      >
        <select
          :id="id"
          v-model="veterinario"
          name="veterinario"
          required
          :aria-describedby="describedBy"
        >
          <option value="">Escolha um veterinário</option>
          <option
            v-for="vet in veterinarios.data.value ?? []"
            :key="vet.id"
            :value="String(vet.id)"
          >
            {{ vet.nome }}
          </option>
        </select>
      </FormField>
      <FormField label="Dia da semana" :errors="campos.dia_semana" v-slot="{ id, describedBy }">
        <select :id="id" v-model.number="dia" name="dia_semana" :aria-describedby="describedBy">
          <option v-for="item in dias" :key="item.id" :value="item.id">{{ item.nome }}</option>
        </select>
      </FormField>
      <FormField label="Hora de início" :errors="campos.hora_inicio" v-slot="{ id, describedBy }"
        ><input
          :id="id"
          v-model="inicio"
          name="hora_inicio"
          type="time"
          required
          :aria-describedby="describedBy"
      /></FormField>
      <FormField label="Hora de fim" :errors="campos.hora_fim" v-slot="{ id, describedBy }"
        ><input
          :id="id"
          v-model="fim"
          name="hora_fim"
          type="time"
          required
          :aria-describedby="describedBy"
      /></FormField>
      <FormField label="Estado" :errors="campos.ativo" v-slot="{ id, describedBy }"
        ><select :id="id" v-model="ativo" name="ativo" :aria-describedby="describedBy">
          <option :value="true">Ativo</option>
          <option :value="false">Inativo</option>
        </select></FormField
      >
      <p v-if="geral" class="error geral" role="alert">{{ geral }}</p>
      <button type="submit" :disabled="aEnviar">{{ aEnviar ? 'A guardar…' : 'Guardar' }}</button>
    </form>
  </StateView>
</template>
