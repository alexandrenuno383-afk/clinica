<script setup lang="ts">
import { ref, watch } from 'vue'
import { useRoute } from 'vue-router'
import { api, unwrap } from '@/api/client'
import PaginacaoLista from '@/components/PaginacaoLista.vue'
import StateView from '@/components/StateView.vue'
import { useFetch } from '@/composables/useFetch'
import { useQueryParams } from '@/composables/useQueryParams'
import { useAuthStore } from '@/stores/auth'
import type { EspecialidadeVeterinaria } from '@/types'

const auth = useAuthStore()
const route = useRoute()
const q = useQueryParams()
const especialidades: EspecialidadeVeterinaria[] = [
  'geral',
  'cirurgia',
  'dermatologia',
  'cardiologia',
  'exoticos',
]
const { data, error, loading, reload } = useFetch(() =>
  unwrap(
    api.GET('/api/v1/veterinarios/', {
      params: {
        query: {
          search: q.texto('search') || undefined,
          especialidade: especialidades.includes(
            q.texto('especialidade') as EspecialidadeVeterinaria,
          )
            ? (q.texto('especialidade') as EspecialidadeVeterinaria)
            : undefined,
          ativo: q.texto('ativo') ? q.texto('ativo') === 'true' : undefined,
          page: q.inteiro('page'),
        },
      },
    }),
  ),
)
const pesquisa = ref(q.texto('search'))
watch(
  () => route.query.search,
  () => (pesquisa.value = q.texto('search')),
)
</script>

<template>
  <h1>Veterinários</h1>
  <form class="filtros" role="search" @submit.prevent="q.mudar({ search: pesquisa })">
    <label
      >Pesquisa
      <input v-model.trim="pesquisa" name="search" placeholder="nome ou especialidade" /></label
    ><button type="submit">Pesquisar</button>
    <label
      >Especialidade
      <select
        name="especialidade"
        :value="q.texto('especialidade')"
        @change="q.mudar({ especialidade: ($event.target as HTMLSelectElement).value })"
      >
        <option value="">Todas</option>
        <option v-for="item in especialidades" :key="item" :value="item">{{ item }}</option>
      </select></label
    >
    <label v-if="auth.isGestor"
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
  </form>
  <StateView
    :loading="loading"
    :error="error"
    :empty="data?.results.length === 0"
    empty-text="Não há veterinários com estes filtros."
    @retry="reload"
  >
    <table v-if="data">
      <thead>
        <tr>
          <th>Nome</th>
          <th>Especialidade</th>
          <th>Estado</th>
        </tr>
      </thead>
      <tbody>
        <tr v-for="vet in data.results" :key="vet.id" class="veterinario">
          <td>
            <RouterLink :to="{ name: 'veterinario', params: { id: vet.id } }">{{
              vet.nome
            }}</RouterLink>
          </td>
          <td>{{ vet.especialidade }}</td>
          <td>
            <span class="badge" :class="vet.ativo ? 'status-ativo' : 'status-inativo'">{{
              vet.ativo ? 'Ativo' : 'Inativo'
            }}</span>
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
