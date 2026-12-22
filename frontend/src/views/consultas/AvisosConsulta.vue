<script setup lang="ts">
import { computed, onUnmounted, watch } from 'vue'
import { api, unwrap } from '@/api/client'
import StateView from '@/components/StateView.vue'
import { useFetch } from '@/composables/useFetch'
import { dataHora } from '@/formato'
import type { Aviso } from '@/types'

/**
 * Os emails ao dono sobre esta consulta. Quem os envia é o worker, depois de a API
 * responder: enquanto houver um pendente, volta a perguntar a cada 2 s, até 30 s.
 */
const props = defineProps<{ id: number }>()

const INTERVALO = 2000
const MAX_PERGUNTAS = 15

const { data, error, loading, reload } = useFetch(() =>
  unwrap(api.GET('/api/v1/consultas/{id}/avisos/', { params: { path: { id: props.id } } })),
)
const pendente = computed(() => !!data.value?.some((a) => a.estado === 'pendente'))

const TIPOS: Record<Aviso['tipo'], string> = {
  marcada: 'Consulta marcada',
  reagendada: 'Consulta reagendada',
  cancelada: 'Consulta cancelada',
}

let perguntas = 0
let relogio: ReturnType<typeof setTimeout> | undefined
// Cada resposta é um array novo: o watch corre em todas, mesmo que nada tenha mudado
watch(data, () => {
  clearTimeout(relogio)
  if (pendente.value && perguntas < MAX_PERGUNTAS) {
    perguntas += 1
    relogio = setTimeout(reload, INTERVALO)
  }
})
onUnmounted(() => clearTimeout(relogio))
</script>

<template>
  <section class="avisos" aria-labelledby="avisos-titulo">
    <h2 id="avisos-titulo">Avisos por email ao dono</h2>
    <StateView
      :loading="loading && !data"
      :error="error"
      :empty="data?.length === 0"
      empty-text="Ainda não foi enviado nenhum aviso sobre esta consulta."
      @retry="reload"
    >
      <ul v-if="data" aria-live="polite">
        <li v-for="aviso in data" :key="aviso.id" class="envio">
          {{ TIPOS[aviso.tipo] }} ({{ dataHora(aviso.inicio) }}):
          <strong v-if="aviso.estado === 'enviado' && aviso.enviado_em">
            enviado em {{ dataHora(aviso.enviado_em) }}
          </strong>
          <strong v-else-if="aviso.estado === 'pendente'">a enviar…</strong>
          <strong v-else class="error">não foi possível enviar</strong>
        </li>
      </ul>
    </StateView>
  </section>
</template>

<style scoped>
ul {
  list-style: none;
  padding: 0;
}

.envio {
  padding: 0.5rem 0;
}
</style>
