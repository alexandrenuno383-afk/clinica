<script setup lang="ts">
import { useRouter } from 'vue-router'
import { api, unwrap } from '@/api/client'
import StateView from '@/components/StateView.vue'
import { useFetch } from '@/composables/useFetch'
import { useAuthStore } from '@/stores/auth'

const props = defineProps<{ id: number }>()
const router = useRouter()
const auth = useAuthStore()
const { data, error, loading, reload } = useFetch(() =>
  unwrap(api.GET('/api/v1/veterinarios/{id}/', { params: { path: { id: props.id } } })),
)
</script>

<template>
  <StateView :loading="loading" :error="error" @retry="reload">
    <template v-if="data"
      ><h1>{{ data.nome }}</h1>
      <dl>
        <dt>Especialidade</dt>
        <dd>{{ data.especialidade }}</dd>
        <dt>Estado</dt>
        <dd>{{ data.ativo ? 'Ativo' : 'Inativo' }}</dd>
        <template v-if="!auth.isCliente"
          ><dt>Utilizador</dt>
          <dd>{{ data.username }}</dd>
          <dt>Email</dt>
          <dd>{{ data.email }}</dd>
          <dt>Cédula</dt>
          <dd>{{ data.cedula }}</dd>
          <dt>Telefone</dt>
          <dd>{{ data.telefone || 'Não indicado' }}</dd></template
        >
      </dl>
      <button type="button" @click="router.push({ name: 'veterinarios' })">
        Voltar aos veterinários
      </button></template
    >
  </StateView>
</template>
