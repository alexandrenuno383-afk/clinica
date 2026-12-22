<script setup lang="ts">
import { computed, ref } from 'vue'
import { useRouter } from 'vue-router'
import { api, ApiError, unwrap } from '@/api/client'
import { mensagemDeErro } from '@/api/erros'
import StateView from '@/components/StateView.vue'
import { useFetch } from '@/composables/useFetch'
import { ESTADOS_CONSULTA, dataHora, euros, localParaIso } from '@/formato'
import { useAuthStore } from '@/stores/auth'
import type { Consulta, MetodoPagamento } from '@/types'
import AvisosConsulta from './AvisosConsulta.vue'

const props = defineProps<{ id: number }>()
const auth = useAuthStore()
const router = useRouter()

const { data, error, loading, reload } = useFetch(() =>
  unwrap(api.GET('/api/v1/consultas/{id}/', { params: { path: { id: props.id } } })),
)

// N2 (Nuno): confirmar o dono pelo endpoint de animais antes de mostrar «Pagar».
const animal = useFetch(async () => {
  const consulta = data.value
  if (!auth.isCliente || consulta?.estado !== 'realizada') return null
  return unwrap(api.GET('/api/v1/animais/{id}/', { params: { path: { id: consulta.animal } } }))
})
const podePagar = computed(
  () =>
    auth.isCliente &&
    data.value?.estado === 'realizada' &&
    data.value.pagamento_estado !== 'pendente' &&
    data.value.pagamento_estado !== 'pago' &&
    animal.data.value?.dono === auth.user?.id,
)
const metodo = ref<MetodoPagamento>('multibanco')

const DIA = 24 * 60 * 60 * 1000

// As regras da API refletidas na interface (a API volta a verificá-las):
// - realizar: o veterinário da consulta ou o gestor. O veterinário só recebe as suas
//   consultas (as outras dão 404), por isso, se a vê, é o veterinário dela.
// - cancelar: quem a vê; o cliente só com pelo menos 24 h de antecedência.
const marcada = computed(() => data.value?.estado === 'marcada')
const podeRealizar = computed(() => marcada.value && (auth.isVeterinario || auth.isGestor))
const clienteForaDePrazo = computed(
  () => auth.isCliente && !!data.value && new Date(data.value.inicio).getTime() - Date.now() < DIA,
)

// - reagendar: o gestor, ou o dono com as mesmas 24 h (o veterinário recebe 403).
const podeReagendar = computed(
  () => marcada.value && (auth.isGestor || (auth.isCliente && !clienteForaDePrazo.value)),
)
const novoInicio = ref('')

const aEnviar = ref(false)
const erroAcao = ref<string | null>(null)
const sucesso = ref<string | null>(null)

/** Um 400 traz o motivo num campo (ex.: inicio: «só com 24 h»); o resto usa o detail. */
function mensagemAcao(e: unknown): string {
  if (e instanceof ApiError && e.status === 400) {
    const mensagens = Object.values(e.fieldErrors).flat()
    if (mensagens.length) return mensagens.join(' ')
  }
  return mensagemDeErro(e)
}

async function executar(acao: 'realizar' | 'cancelar', feito: string) {
  aEnviar.value = true
  erroAcao.value = null
  sucesso.value = null
  try {
    const opcoes = { params: { path: { id: props.id } } }
    const atualizada: Consulta = await unwrap(
      acao === 'realizar'
        ? api.POST('/api/v1/consultas/{id}/realizar/', opcoes)
        : api.POST('/api/v1/consultas/{id}/cancelar/', opcoes),
    )
    data.value = atualizada
    sucesso.value = feito
  } catch (e) {
    // Um 409 (já realizada/cancelada por outro) mostra o detail da API, tal como vem
    erroAcao.value = mensagemAcao(e)
  } finally {
    aEnviar.value = false
  }
}

function cancelar() {
  if (window.confirm('Cancelar esta consulta? Não se pode desfazer.')) {
    executar('cancelar', 'Consulta cancelada.')
  }
}

async function reagendar() {
  if (!novoInicio.value) return
  aEnviar.value = true
  erroAcao.value = null
  sucesso.value = null
  try {
    data.value = await unwrap(
      api.PATCH('/api/v1/consultas/{id}/', {
        params: { path: { id: props.id } },
        body: { inicio: localParaIso(novoInicio.value) },
      }),
    )
    sucesso.value = 'Consulta reagendada.'
    novoInicio.value = ''
  } catch (e) {
    // 400 (fora do horário, menos de 24 h) ou 409 (horário ocupado): a data fica no campo
    erroAcao.value = mensagemAcao(e)
  } finally {
    aEnviar.value = false
  }
}

async function pagar() {
  aEnviar.value = true
  erroAcao.value = null
  sucesso.value = null
  try {
    await unwrap(
      api.POST('/api/v1/consultas/{id}/pagar/', {
        params: { path: { id: props.id } },
        body: { metodo: metodo.value },
      }),
    )
    await router.push({ name: 'pagamentos' })
  } catch (e) {
    erroAcao.value = mensagemAcao(e)
  } finally {
    aEnviar.value = false
  }
}
</script>

<template>
  <p><RouterLink :to="{ name: 'consultas' }">‹ Consultas</RouterLink></p>

  <StateView :loading="loading" :error="error" @retry="reload">
    <template v-if="data">
      <h1>Consulta de {{ data.animal_nome }}</h1>
      <dl>
        <dt>Data</dt>
        <dd>{{ dataHora(data.inicio) }}</dd>
        <dt>Veterinário</dt>
        <dd>{{ data.veterinario_nome }}</dd>
        <dt>Estado</dt>
        <dd>
          <span class="badge estado" :class="`status-${data.estado}`">{{
            ESTADOS_CONSULTA[data.estado]
          }}</span>
        </dd>
        <dt v-if="data.motivo">Motivo</dt>
        <dd v-if="data.motivo">{{ data.motivo }}</dd>
      </dl>

      <h2>Serviços</h2>
      <table>
        <thead>
          <tr>
            <th>Serviço</th>
            <th>Qtd.</th>
            <th>Preço</th>
            <th>Subtotal</th>
          </tr>
        </thead>
        <tbody>
          <tr v-for="linha in data.linhas" :key="linha.id" class="linha">
            <td>{{ linha.servico_nome }}</td>
            <td>{{ linha.quantidade }}</td>
            <td>{{ euros(linha.preco_unitario) }}</td>
            <td>{{ euros(linha.subtotal) }}</td>
          </tr>
        </tbody>
        <tfoot>
          <tr>
            <th colspan="3">Total</th>
            <th class="total">{{ euros(data.total) }}</th>
          </tr>
        </tfoot>
      </table>

      <section class="acoes">
        <button
          v-if="podeRealizar"
          type="button"
          :disabled="aEnviar"
          @click="executar('realizar', 'Consulta realizada.')"
        >
          Marcar como realizada
        </button>
        <template v-if="marcada">
          <button
            type="button"
            class="cancelar"
            :disabled="aEnviar || clienteForaDePrazo"
            @click="cancelar"
          >
            Cancelar consulta
          </button>
          <span v-if="clienteForaDePrazo" class="hint">
            Só pode cancelar ou reagendar até 24 h antes; contacte a clínica.
          </span>
        </template>
        <template v-if="data.estado === 'realizada'">
          <RouterLink class="registos" :to="{ name: 'registos', query: { consulta: data.id } }">
            Registos clínicos
          </RouterLink>
          <RouterLink
            v-if="auth.isVeterinario"
            class="escrever-registo"
            :to="{ name: 'registo-novo', query: { consulta: data.id } }"
          >
            Escrever registo
          </RouterLink>
          <template v-if="podePagar">
            <label for="metodo-pagamento">Método de pagamento</label>
            <select id="metodo-pagamento" v-model="metodo" name="metodo">
              <option value="multibanco">Multibanco</option>
              <option value="mbway">MB WAY</option>
              <option value="cartao">Cartão</option>
              <option value="numerario">Numerário</option>
            </select>
            <button type="button" :disabled="aEnviar" @click="pagar">Pagar</button>
          </template>
          <p v-if="auth.isCliente && animal.error.value" class="error" role="alert">
            Não foi possível confirmar o dono do animal: {{ mensagemDeErro(animal.error.value) }}
          </p>
        </template>
      </section>
      <form v-if="podeReagendar" class="reagendar filtros" @submit.prevent="reagendar">
        <label>
          Nova data e hora
          <input
            id="novo-inicio"
            v-model="novoInicio"
            name="inicio"
            type="datetime-local"
            step="1800"
            required
          />
        </label>
        <button type="submit" class="button-secondary" :disabled="aEnviar || !novoInicio">
          Reagendar
        </button>
      </form>
      <p v-if="sucesso" class="ok" role="status">{{ sucesso }}</p>
      <p v-if="erroAcao" class="error" role="alert">{{ erroAcao }}</p>

      <!-- A key muda com cada alteração da consulta: volta a carregar os avisos -->
      <AvisosConsulta :id="data.id" :key="data.atualizado_em" />
    </template>
  </StateView>
</template>

<style scoped>
dl {
  display: grid;
  grid-template-columns: max-content 1fr;
  gap: 0.25rem 1rem;
}

dd {
  margin: 0;
}

.acoes {
  display: flex;
  flex-wrap: wrap;
  gap: 0.75rem;
  align-items: center;
  margin-top: 1rem;
}
</style>
