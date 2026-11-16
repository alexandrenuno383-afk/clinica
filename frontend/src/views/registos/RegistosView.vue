<script setup lang="ts">
import { computed, ref, watch } from 'vue'
import { useRoute } from 'vue-router'
import { api, unwrap } from '@/api/client'
import PaginacaoLista from '@/components/PaginacaoLista.vue'
import StateView from '@/components/StateView.vue'
import { useFetch } from '@/composables/useFetch'
import { useQueryParams } from '@/composables/useQueryParams'
import { dataHora } from '@/formato'
import { useAuthStore } from '@/stores/auth'

const auth = useAuthStore()
const route = useRoute()
const q = useQueryParams()

// A API filtra por papel: o dono recebe os dos seus animais, o veterinário os das
// suas consultas, o gestor todos. ?animal= e ?consulta= estreitam a lista.
const { data, error, loading, reload } = useFetch(() =>
  unwrap(
    api.GET('/api/v1/registos-clinicos/', {
      params: {
        query: {
          animal: q.id('animal'),
          consulta: q.id('consulta'),
          search: q.texto('search') || undefined,
          page: q.inteiro('page'),
        },
      },
    }),
  ),
)

const consulta = computed(() => q.id('consulta'))
const titulo = computed(() => {
  if (consulta.value) return `Registos da consulta #${consulta.value}`
  return auth.isCliente ? 'Registos clínicos dos meus animais' : 'Registos clínicos'
})

const pesquisa = ref(q.texto('search'))
watch(
  () => route.query.search,
  () => (pesquisa.value = q.texto('search')),
)
</script>

<template>
  <h1>{{ titulo }}</h1>

  <form class="filtros" role="search" @submit.prevent="q.mudar({ search: pesquisa })">
    <label>
      Diagnóstico
      <input v-model.trim="pesquisa" name="search" placeholder="pesquisar no diagnóstico" />
    </label>
    <button type="submit">Pesquisar</button>
    <RouterLink v-if="q.id('animal') || consulta" :to="{ name: 'registos' }">
      Ver todos
    </RouterLink>
    <!-- Só o veterinário escreve, e a partir de uma consulta (a API verifica que é dele e realizada) -->
    <RouterLink
      v-if="auth.isVeterinario && consulta"
      class="novo"
      :to="{ name: 'registo-novo', query: { consulta } }"
    >
      + Escrever registo
    </RouterLink>
  </form>

  <StateView
    :loading="loading"
    :error="error"
    :empty="data?.results.length === 0"
    :empty-text="
      auth.isVeterinario
        ? 'Sem registos. Escreva-os a partir do detalhe de uma consulta realizada.'
        : 'Ainda não há registos clínicos.'
    "
    @retry="reload"
  >
    <table v-if="data">
      <thead>
        <tr>
          <th>Data</th>
          <th>Animal</th>
          <th>Diagnóstico</th>
          <th>Peso</th>
          <th>Veterinário</th>
        </tr>
      </thead>
      <tbody>
        <tr v-for="r in data.results" :key="r.id" class="registo">
          <td>
            <RouterLink :to="{ name: 'registo', params: { id: r.id } }">
              {{ dataHora(r.criado_em) }}
            </RouterLink>
          </td>
          <td>
            <RouterLink :to="{ name: 'registos', query: { animal: r.animal } }">
              {{ r.animal_nome }}
            </RouterLink>
          </td>
          <td>{{ r.diagnostico }}</td>
          <td>{{ r.peso_kg }} kg</td>
          <td>{{ r.autor_nome }}</td>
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
