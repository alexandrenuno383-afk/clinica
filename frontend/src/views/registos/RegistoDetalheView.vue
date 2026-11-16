<script setup lang="ts">
import { api, unwrap } from '@/api/client'
import StateView from '@/components/StateView.vue'
import { useFetch } from '@/composables/useFetch'
import { dataHora } from '@/formato'
import { useAuthStore } from '@/stores/auth'

const props = defineProps<{ id: number }>()
const auth = useAuthStore()

const { data, error, loading, reload } = useFetch(() =>
  unwrap(api.GET('/api/v1/registos-clinicos/{id}/', { params: { path: { id: props.id } } })),
)
</script>

<template>
  <p><RouterLink :to="{ name: 'registos' }">‹ Registos clínicos</RouterLink></p>

  <StateView :loading="loading" :error="error" @retry="reload">
    <template v-if="data">
      <h1>Registo clínico de {{ data.animal_nome }}</h1>
      <dl>
        <dt>Consulta</dt>
        <dd>
          <RouterLink :to="{ name: 'consulta', params: { id: data.consulta } }">
            #{{ data.consulta }}
          </RouterLink>
        </dd>
        <dt>Veterinário</dt>
        <dd>{{ data.autor_nome }}</dd>
        <dt>Escrito em</dt>
        <dd>{{ dataHora(data.criado_em) }}</dd>
        <dt>Diagnóstico</dt>
        <dd class="diagnostico">{{ data.diagnostico }}</dd>
        <dt>Tratamento</dt>
        <dd>{{ data.tratamento }}</dd>
        <dt>Peso</dt>
        <dd>{{ data.peso_kg }} kg</dd>
        <template v-if="data.observacoes">
          <dt>Observações</dt>
          <dd>{{ data.observacoes }}</dd>
        </template>
      </dl>
      <!-- O veterinário só recebe os registos das suas consultas: se o vê, pode corrigi-lo.
           O dono e o gestor só leem (a API dá-lhes 403 no PATCH). -->
      <RouterLink
        v-if="auth.isVeterinario"
        class="editar"
        :to="{ name: 'registo-editar', params: { id: data.id } }"
      >
        Corrigir registo
      </RouterLink>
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
  white-space: pre-line;
}
</style>
