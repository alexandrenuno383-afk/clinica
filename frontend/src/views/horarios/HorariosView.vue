<script setup lang="ts">
import { computed, ref, watch } from 'vue'
import { useRoute } from 'vue-router'
import { api, unwrap } from '@/api/client'
import PaginacaoLista from '@/components/PaginacaoLista.vue'
import StateView from '@/components/StateView.vue'
import { useFetch } from '@/composables/useFetch'
import { useQueryParams } from '@/composables/useQueryParams'
import { todasAsPaginas } from '@/formato'
import { useAuthStore } from '@/stores/auth'
import type { DiaSemana, Horario, Veterinario } from '@/types'

const dias: { id: DiaSemana; nome: string }[] = [
  { id: 0, nome: 'Segunda-feira' },
  { id: 1, nome: 'Terça-feira' },
  { id: 2, nome: 'Quarta-feira' },
  { id: 3, nome: 'Quinta-feira' },
  { id: 4, nome: 'Sexta-feira' },
  { id: 5, nome: 'Sábado' },
  { id: 6, nome: 'Domingo' },
]
const auth = useAuthStore()
const route = useRoute()
const q = useQueryParams()
const podeGerir = computed(() => auth.isGestor || auth.isVeterinario)
const { data, error, loading, reload } = useFetch(async () => {
  const dia = Number(q.texto('dia_semana'))
  const diaValido = Number.isInteger(dia) && dias.some((item) => item.id === dia)
  const resposta = await unwrap(
    api.GET('/api/v1/horarios/', {
      params: {
        query: {
          search: q.texto('search') || undefined,
          dia_semana: diaValido ? (dia as DiaSemana) : undefined,
          ativo: q.texto('ativo') ? q.texto('ativo') === 'true' : undefined,
          veterinario: auth.isGestor ? q.id('veterinario') : undefined,
          page: q.inteiro('page'),
        },
      },
    }),
  )
  const veterinarios = await todasAsPaginas<Veterinario>((page) =>
    unwrap(api.GET('/api/v1/veterinarios/', { params: { query: { page } } })),
  )
  return { ...resposta, veterinarios }
})
const pesquisa = ref(q.texto('search'))
watch(
  () => route.query.search,
  () => (pesquisa.value = q.texto('search')),
)
const erroAcao = ref<string | null>(null)
const emCurso = ref(false)

function veterinarioNome(id: number) {
  return data.value?.veterinarios.find((veterinario) => veterinario.id === id)?.nome ?? `#${id}`
}

async function apagar(horario: Horario) {
  if (!window.confirm('Apagar este horário?')) return
  emCurso.value = true
  erroAcao.value = null
  try {
    await unwrap(api.DELETE('/api/v1/horarios/{id}/', { params: { path: { id: horario.id } } }))
    await reload()
  } catch (e) {
    erroAcao.value = e instanceof Error ? e.message : 'Não foi possível apagar o horário.'
  } finally {
    emCurso.value = false
  }
}
</script>

<template>
  <h1>{{ auth.isCliente ? 'Horários dos veterinários' : 'Horários' }}</h1>
  <form class="filtros" role="search" @submit.prevent="q.mudar({ search: pesquisa })">
    <label
      >Pesquisa <input v-model.trim="pesquisa" name="search" placeholder="nome do veterinário"
    /></label>
    <button type="submit">Pesquisar</button>
    <label
      >Dia
      <select
        name="dia_semana"
        :value="q.texto('dia_semana')"
        @change="q.mudar({ dia_semana: ($event.target as HTMLSelectElement).value })"
      >
        <option value="">Todos</option>
        <option v-for="dia in dias" :key="dia.id" :value="dia.id">{{ dia.nome }}</option>
      </select></label
    >
    <label
      >Estado
      <select
        name="ativo"
        :value="q.texto('ativo')"
        @change="q.mudar({ ativo: ($event.target as HTMLSelectElement).value })"
      >
        <option value="">Todos</option>
        <option value="true">Ativos</option>
        <option value="false">Inativos</option>
      </select></label
    >
    <label v-if="auth.isGestor"
      >Veterinário
      <select
        name="veterinario"
        :value="q.texto('veterinario')"
        @change="q.mudar({ veterinario: ($event.target as HTMLSelectElement).value })"
      >
        <option value="">Todos</option>
        <option v-for="vet in data?.veterinarios ?? []" :key="vet.id" :value="vet.id">
          {{ vet.nome }}
        </option>
      </select></label
    >
    <RouterLink v-if="podeGerir" :to="{ name: 'horario-novo' }">+ Novo horário</RouterLink>
  </form>
  <p v-if="erroAcao" class="error" role="alert">{{ erroAcao }}</p>
  <StateView
    :loading="loading"
    :error="error"
    :empty="data?.results.length === 0"
    empty-text="Não há horários com estes filtros."
    @retry="reload"
  >
    <table v-if="data">
      <thead>
        <tr>
          <th>Veterinário</th>
          <th>Dia</th>
          <th>Início</th>
          <th>Fim</th>
          <th>Estado</th>
          <th v-if="podeGerir">Ações</th>
        </tr>
      </thead>
      <tbody>
        <tr v-for="horario in data.results" :key="horario.id" class="horario">
          <td>{{ veterinarioNome(horario.veterinario) }}</td>
          <td>{{ dias[horario.dia_semana]?.nome }}</td>
          <td>{{ horario.hora_inicio.slice(0, 5) }}</td>
          <td>{{ horario.hora_fim.slice(0, 5) }}</td>
          <td>
            <span class="badge" :class="horario.ativo ? 'status-ativo' : 'status-inativo'">{{
              horario.ativo ? 'Ativo' : 'Inativo'
            }}</span>
          </td>
          <td v-if="podeGerir">
            <RouterLink :to="{ name: 'horario-editar', params: { id: horario.id } }"
              >Editar</RouterLink
            >
            <button type="button" :disabled="emCurso" @click="apagar(horario)">Apagar</button>
          </td>
        </tr>
      </tbody>
    </table>
    <PaginacaoLista
      v-if="data"
      :page="q.inteiro('page')"
      :count="data.count"
      @ir="(page) => q.mudar({ page })"
    />
  </StateView>
</template>
