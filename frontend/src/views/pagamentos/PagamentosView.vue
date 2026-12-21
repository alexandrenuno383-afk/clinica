<script setup lang="ts">
import { computed, ref, watch } from 'vue'
import { useRoute } from 'vue-router'
import { api, unwrap } from '@/api/client'
import PaginacaoLista from '@/components/PaginacaoLista.vue'
import StateView from '@/components/StateView.vue'
import { useFetch } from '@/composables/useFetch'
import { useQueryParams } from '@/composables/useQueryParams'
import { dataHora, euros } from '@/formato'
import { useAuthStore } from '@/stores/auth'
import type { EstadoPagamento, MetodoPagamento } from '@/types'

const props = withDefaults(defineProps<{ gestao?: boolean }>(), { gestao: false })
const auth = useAuthStore()
const route = useRoute()
const q = useQueryParams()
const estados: EstadoPagamento[] = ['pendente', 'pago', 'cancelado']
const metodos: MetodoPagamento[] = ['multibanco', 'mbway', 'cartao', 'numerario']
const rotulosEstado: Record<EstadoPagamento, string> = {
  pendente: 'Pendente',
  pago: 'Pago',
  cancelado: 'Cancelado',
}
const rotulosMetodo: Record<MetodoPagamento, string> = {
  multibanco: 'Multibanco',
  mbway: 'MB WAY',
  cartao: 'Cartão',
  numerario: 'Numerário',
}
const podeGerir = computed(() => props.gestao && auth.isGestor)

const { data, error, loading, reload } = useFetch(() =>
  unwrap(
    api.GET('/api/v1/pagamentos/', {
      params: {
        query: {
          search: q.texto('search') || undefined,
          estado: estados.includes(q.texto('estado') as EstadoPagamento)
            ? (q.texto('estado') as EstadoPagamento)
            : undefined,
          metodo: metodos.includes(q.texto('metodo') as MetodoPagamento)
            ? (q.texto('metodo') as MetodoPagamento)
            : undefined,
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
const acaoEmCurso = ref<number | null>(null)
const erroAcao = ref<string | null>(null)
const sucesso = ref<string | null>(null)

async function executar(id: number, acao: 'confirmar' | 'cancelar') {
  acaoEmCurso.value = id
  erroAcao.value = null
  sucesso.value = null
  try {
    const opcoes = { params: { path: { id } } }
    if (acao === 'confirmar') await unwrap(api.POST('/api/v1/pagamentos/{id}/confirmar/', opcoes))
    else await unwrap(api.POST('/api/v1/pagamentos/{id}/cancelar/', opcoes))
    sucesso.value = acao === 'confirmar' ? 'Pagamento confirmado.' : 'Pagamento cancelado.'
    await reload()
  } catch (e) {
    erroAcao.value = e instanceof Error ? e.message : 'Não foi possível alterar o pagamento.'
  } finally {
    acaoEmCurso.value = null
  }
}

function cancelar(id: number) {
  if (window.confirm('Cancelar este pagamento pendente?')) executar(id, 'cancelar')
}
</script>

<template>
  <h1>
    {{ podeGerir ? 'Gerir pagamentos' : auth.isCliente ? 'Os meus pagamentos' : 'Pagamentos' }}
  </h1>
  <p v-if="auth.isGestor && !podeGerir">
    <RouterLink :to="{ name: 'pagamentos-gestao' }">Abrir gestão de pagamentos</RouterLink>
  </p>
  <form class="filtros" role="search" @submit.prevent="q.mudar({ search: pesquisa })">
    <label
      >Pesquisa <input v-model.trim="pesquisa" name="search" placeholder="referência ou animal"
    /></label>
    <button type="submit">Pesquisar</button>
    <label
      >Estado
      <select
        name="estado"
        :value="q.texto('estado')"
        @change="q.mudar({ estado: ($event.target as HTMLSelectElement).value })"
      >
        <option value="">Todos</option>
        <option v-for="estado in estados" :key="estado" :value="estado">
          {{ rotulosEstado[estado] }}
        </option>
      </select></label
    >
    <label
      >Método
      <select
        name="metodo"
        :value="q.texto('metodo')"
        @change="q.mudar({ metodo: ($event.target as HTMLSelectElement).value })"
      >
        <option value="">Todos</option>
        <option v-for="metodo in metodos" :key="metodo" :value="metodo">
          {{ rotulosMetodo[metodo] }}
        </option>
      </select></label
    >
  </form>
  <p v-if="sucesso" class="ok" role="status">{{ sucesso }}</p>
  <p v-if="erroAcao" class="error" role="alert">{{ erroAcao }}</p>
  <StateView
    :loading="loading"
    :error="error"
    :empty="data?.results.length === 0"
    empty-text="Não há pagamentos com estes filtros."
    @retry="reload"
  >
    <table v-if="data">
      <thead>
        <tr>
          <th>Data</th>
          <th>Consulta</th>
          <th>Valor</th>
          <th>Método</th>
          <th>Estado</th>
          <th v-if="podeGerir">Ações</th>
        </tr>
      </thead>
      <tbody>
        <tr v-for="pagamento in data.results" :key="pagamento.id" class="pagamento">
          <td>{{ dataHora(pagamento.criado_em) }}</td>
          <td>#{{ pagamento.consulta }} · animal #{{ pagamento.consulta_animal }}</td>
          <td>{{ euros(pagamento.valor) }}</td>
          <td>{{ rotulosMetodo[pagamento.metodo] }}</td>
          <td>
            <span class="badge" :class="`status-${pagamento.estado}`">{{
              rotulosEstado[pagamento.estado]
            }}</span>
          </td>
          <td v-if="podeGerir && pagamento.estado === 'pendente'">
            <button
              type="button"
              :disabled="acaoEmCurso !== null"
              @click="executar(pagamento.id, 'confirmar')"
            >
              {{ acaoEmCurso === pagamento.id ? 'A atualizar…' : 'Confirmar' }}
            </button>
            <button type="button" :disabled="acaoEmCurso !== null" @click="cancelar(pagamento.id)">
              Cancelar
            </button>
          </td>
          <td v-else-if="podeGerir">—</td>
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
