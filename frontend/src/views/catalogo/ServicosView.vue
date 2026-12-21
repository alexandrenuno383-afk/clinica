<script setup lang="ts">
import { ref, watch } from 'vue'
import { useRoute } from 'vue-router'
import { api, unwrap } from '@/api/client'
import PaginacaoLista from '@/components/PaginacaoLista.vue'
import StateView from '@/components/StateView.vue'
import { useFetch } from '@/composables/useFetch'
import { useQueryParams } from '@/composables/useQueryParams'
import { euros } from '@/formato'
import { useAuthStore } from '@/stores/auth'

const auth = useAuthStore()
const route = useRoute()
const q = useQueryParams()
const { data, error, loading, reload } = useFetch(() =>
  unwrap(
    api.GET('/api/v1/servicos/', {
      params: {
        query: {
          search: q.texto('search') || undefined,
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
  <h1>Serviços</h1>
  <form class="filtros" role="search" @submit.prevent="q.mudar({ search: pesquisa })">
    <label
      >Pesquisa <input v-model.trim="pesquisa" name="search" placeholder="nome ou código"
    /></label>
    <button type="submit">Pesquisar</button>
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
    empty-text="Não há serviços com estes filtros."
    @retry="reload"
  >
    <table v-if="data">
      <thead>
        <tr>
          <th>Nome</th>
          <th>Código</th>
          <th>Preço</th>
          <th>Duração</th>
          <th>Estado</th>
        </tr>
      </thead>
      <tbody>
        <tr v-for="servico in data.results" :key="servico.id" class="servico">
          <td>
            <RouterLink :to="{ name: 'servico', params: { id: servico.id } }">{{
              servico.nome
            }}</RouterLink>
          </td>
          <td>{{ servico.codigo }}</td>
          <td>{{ euros(servico.preco) }}</td>
          <td>{{ servico.duracao_min }} min</td>
          <td>
            <span class="badge" :class="servico.ativo ? 'status-ativo' : 'status-inativo'">{{
              servico.ativo ? 'Ativo' : 'Inativo'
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
