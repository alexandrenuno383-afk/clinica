<script setup lang="ts">
import { computed, ref } from 'vue'
import { useRouter } from 'vue-router'
import { api, unwrap } from '@/api/client'
import StateView from '@/components/StateView.vue'
import { useFetch } from '@/composables/useFetch'
import { ESPECIES } from '@/formato'
import { useAuthStore } from '@/stores/auth'

const props = defineProps<{ id: number }>()
const router = useRouter()
const auth = useAuthStore()
const { data, error, loading, reload } = useFetch(() =>
  unwrap(api.GET('/api/v1/animais/{id}/', { params: { path: { id: props.id } } })),
)
const geral = ref<string | null>(null)
const aArquivar = ref(false)
const podeEditar = computed(
  () =>
    !!data.value &&
    !data.value.arquivado &&
    (auth.isGestor || (auth.isCliente && data.value.dono === auth.user?.id)),
)

async function arquivar() {
  if (!data.value) return
  // Arquivar esconde o animal das listas e de novas consultas: pede confirmação antes
  if (
    !window.confirm(
      `Arquivar ${data.value.nome}? Deixa de aparecer nas listas e em novas consultas.`,
    )
  )
    return
  geral.value = null
  aArquivar.value = true
  try {
    await unwrap(
      api.POST('/api/v1/animais/{id}/arquivar/', { params: { path: { id: data.value.id } } }),
    )
    await reload()
  } catch (e) {
    geral.value = e instanceof Error ? e.message : 'Não foi possível arquivar o animal.'
  } finally {
    aArquivar.value = false
  }
}
</script>

<template>
  <StateView :loading="loading" :error="error" @retry="reload">
    <template v-if="data">
      <h1>{{ data.nome }}</h1>
      <dl>
        <dt>Espécie</dt>
        <dd>{{ ESPECIES[data.especie] }}</dd>
        <dt>Raça</dt>
        <dd>{{ data.raca || 'Não indicada' }}</dd>
        <dt>Nascimento</dt>
        <dd>{{ data.data_nascimento || 'Não indicado' }}</dd>
        <dt>Dono</dt>
        <dd>{{ data.dono_nome }}</dd>
        <dt>Estado</dt>
        <dd>{{ data.arquivado ? 'Arquivado' : 'Ativo' }}</dd>
      </dl>
      <p v-if="geral" class="error" role="alert">{{ geral }}</p>
      <RouterLink v-if="podeEditar" :to="{ name: 'animal-editar', params: { id: data.id } }"
        >Editar</RouterLink
      >
      <button v-if="podeEditar" type="button" :disabled="aArquivar" @click="arquivar">
        {{ aArquivar ? 'A arquivar…' : 'Arquivar animal' }}
      </button>
      <button type="button" @click="router.push({ name: 'animais' })">Voltar à lista</button>
    </template>
  </StateView>
</template>
