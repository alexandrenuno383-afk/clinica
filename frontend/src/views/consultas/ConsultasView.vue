<script setup lang="ts">
import { computed, ref, watch } from 'vue'
import { useRoute } from 'vue-router'
import { api, unwrap } from '@/api/client'
import PaginacaoLista from '@/components/PaginacaoLista.vue'
import StateView from '@/components/StateView.vue'
import { useFetch } from '@/composables/useFetch'
import { useQueryParams } from '@/composables/useQueryParams'
import { ESTADOS_CONSULTA, dataHora, estadoConsulta, euros } from '@/formato'
import { useAuthStore } from '@/stores/auth'

const auth = useAuthStore()
const route = useRoute()
const q = useQueryParams()

// A API já filtra por papel: o cliente só recebe as dos seus animais, o veterinário
// só as suas, o gestor todas. A lista é a mesma; muda o título.
const titulo = computed(() => (auth.isGestor ? 'Consultas' : 'As minhas consultas'))

// Tudo o que o pedido usa vem do URL: F5 e o botão «voltar» mantêm a lista.
const { data, error, loading, reload } = useFetch(() =>
  unwrap(
    api.GET('/api/v1/consultas/', {
      params: {
        query: {
          search: q.texto('search') || undefined,
          estado: estadoConsulta(q.texto('estado')),
          ordering: q.texto('ordering') || undefined,
          animal: q.id('animal'),
          page: q.inteiro('page'),
        },
      },
    }),
  ),
)

// A caixa de pesquisa só muda o URL ao submeter (não um pedido por tecla).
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
      Pesquisa
      <input v-model.trim="pesquisa" name="search" placeholder="animal, veterinário, motivo" />
    </label>
    <button type="submit">Pesquisar</button>
    <label>
      Estado
      <select
        name="estado"
        :value="q.texto('estado')"
        @change="q.mudar({ estado: ($event.target as HTMLSelectElement).value })"
      >
        <option value="">Todos</option>
        <option v-for="(rotulo, valor) in ESTADOS_CONSULTA" :key="valor" :value="valor">
          {{ rotulo }}
        </option>
      </select>
    </label>
    <label>
      Ordem
      <select
        name="ordering"
        :value="q.texto('ordering')"
        @change="q.mudar({ ordering: ($event.target as HTMLSelectElement).value })"
      >
        <option value="">Data (mais antigas primeiro)</option>
        <option value="-inicio">Data (mais recentes primeiro)</option>
        <option value="-total">Total (maior primeiro)</option>
      </select>
    </label>
    <RouterLink v-if="auth.isCliente || auth.isGestor" :to="{ name: 'consulta-nova' }">
      + Nova consulta
    </RouterLink>
  </form>

  <StateView
    :loading="loading"
    :error="error"
    :empty="data?.results.length === 0"
    empty-text="Não há consultas com estes filtros."
    @retry="reload"
  >
    <table v-if="data">
      <thead>
        <tr>
          <th>Data</th>
          <th>Animal</th>
          <th>Veterinário</th>
          <th>Estado</th>
          <th>Total</th>
        </tr>
      </thead>
      <tbody>
        <tr v-for="c in data.results" :key="c.id" class="consulta">
          <td>
            <RouterLink :to="{ name: 'consulta', params: { id: c.id } }">
              {{ dataHora(c.inicio) }}
            </RouterLink>
          </td>
          <td>{{ c.animal_nome }}</td>
          <td>{{ c.veterinario_nome }}</td>
          <td>
            <span class="badge" :class="`status-${c.estado}`">{{
              ESTADOS_CONSULTA[c.estado]
            }}</span>
          </td>
          <td>{{ euros(c.total) }}</td>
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
