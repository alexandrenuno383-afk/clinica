<script setup lang="ts">
import { ref, watch } from 'vue'
import { useRoute } from 'vue-router'
import { api, unwrap } from '@/api/client'
import PaginacaoLista from '@/components/PaginacaoLista.vue'
import StateView from '@/components/StateView.vue'
import { useFetch } from '@/composables/useFetch'
import { useQueryParams } from '@/composables/useQueryParams'
import { ESPECIES } from '@/formato'
import { useAuthStore } from '@/stores/auth'
import type { EspecieAnimal } from '@/types'

const auth = useAuthStore()
const route = useRoute()
const q = useQueryParams()
const especies: EspecieAnimal[] = ['cao', 'gato', 'ave', 'roedor', 'reptil', 'outro']
const { data, error, loading, reload } = useFetch(() =>
  unwrap(
    api.GET('/api/v1/animais/', {
      params: {
        query: {
          search: q.texto('search') || undefined,
          especie: especies.includes(q.texto('especie') as EspecieAnimal)
            ? (q.texto('especie') as EspecieAnimal)
            : undefined,
          arquivado: q.texto('arquivado') ? q.texto('arquivado') === 'true' : undefined,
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
  <h1>{{ auth.isCliente ? 'Os meus animais' : 'Animais' }}</h1>
  <form class="filtros" role="search" @submit.prevent="q.mudar({ search: pesquisa })">
    <label
      >Pesquisa <input v-model.trim="pesquisa" name="search" placeholder="nome ou raça"
    /></label>
    <button type="submit">Pesquisar</button>
    <label>
      Espécie
      <select
        name="especie"
        :value="q.texto('especie')"
        @change="q.mudar({ especie: ($event.target as HTMLSelectElement).value })"
      >
        <option value="">Todas</option>
        <option value="cao">Cão</option>
        <option value="gato">Gato</option>
        <option value="ave">Ave</option>
        <option value="roedor">Roedor</option>
        <option value="reptil">Réptil</option>
        <option value="outro">Outro</option>
      </select>
    </label>
    <label>
      Arquivo
      <select
        name="arquivado"
        :value="q.texto('arquivado')"
        @change="q.mudar({ arquivado: ($event.target as HTMLSelectElement).value })"
      >
        <option value="">Todos</option>
        <option value="false">Ativos</option>
        <option value="true">Arquivados</option>
      </select>
    </label>
    <RouterLink v-if="auth.isCliente || auth.isGestor" :to="{ name: 'animal-novo' }"
      >+ Novo animal</RouterLink
    >
  </form>

  <StateView
    :loading="loading"
    :error="error"
    :empty="data?.results.length === 0"
    empty-text="Não há animais com estes filtros."
    @retry="reload"
  >
    <table v-if="data">
      <thead>
        <tr>
          <th>Nome</th>
          <th>Espécie</th>
          <th>Raça</th>
          <th>Dono</th>
          <th>Estado</th>
        </tr>
      </thead>
      <tbody>
        <tr v-for="animal in data.results" :key="animal.id" class="animal">
          <td>
            <RouterLink :to="{ name: 'animal', params: { id: animal.id } }">{{
              animal.nome
            }}</RouterLink>
          </td>
          <td>{{ ESPECIES[animal.especie] }}</td>
          <td>{{ animal.raca || '—' }}</td>
          <td>{{ animal.dono_nome }}</td>
          <td>
            <span class="badge" :class="animal.arquivado ? 'status-arquivado' : 'status-ativo'">{{
              animal.arquivado ? 'Arquivado' : 'Ativo'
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
