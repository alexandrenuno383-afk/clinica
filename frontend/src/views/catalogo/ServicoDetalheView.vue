<script setup lang="ts">
import { useRouter } from 'vue-router'
import { api, unwrap } from '@/api/client'
import StateView from '@/components/StateView.vue'
import { useFetch } from '@/composables/useFetch'
import { euros } from '@/formato'

const props = defineProps<{ id: number }>()
const router = useRouter()
const { data, error, loading, reload } = useFetch(() =>
  unwrap(api.GET('/api/v1/servicos/{id}/', { params: { path: { id: props.id } } })),
)
</script>

<template>
  <StateView :loading="loading" :error="error" @retry="reload">
    <template v-if="data"
      ><h1>{{ data.nome }}</h1>
      <dl>
        <dt>Código</dt>
        <dd>{{ data.codigo }}</dd>
        <dt>Preço</dt>
        <dd>{{ euros(data.preco) }}</dd>
        <dt>Duração</dt>
        <dd>{{ data.duracao_min }} minutos</dd>
        <dt>Estado</dt>
        <dd>{{ data.ativo ? 'Ativo' : 'Inativo' }}</dd>
      </dl>
      <button type="button" @click="router.push({ name: 'servicos' })">
        Voltar aos serviços
      </button></template
    >
  </StateView>
</template>
