<script setup lang="ts">
import { computed, ref, watch } from 'vue'
import { useRouter } from 'vue-router'
import { api, unwrap } from '@/api/client'
import FormField from '@/components/FormField.vue'
import StateView from '@/components/StateView.vue'
import { useFetch } from '@/composables/useFetch'
import { useFormErrors } from '@/composables/useFormErrors'
import { todasAsPaginas } from '@/formato'
import { useAuthStore } from '@/stores/auth'
import type { EspecieAnimal, Utilizador } from '@/types'

const props = defineProps<{ id?: number }>()
const router = useRouter()
const auth = useAuthStore()
const editar = computed(() => props.id !== undefined)
const animalAtual = useFetch(async () => {
  if (props.id === undefined) return null
  return unwrap(api.GET('/api/v1/animais/{id}/', { params: { path: { id: props.id } } }))
})
const clientes = useFetch(async () => {
  if (!auth.isGestor) return []
  return todasAsPaginas<Utilizador>(async (page) =>
    unwrap(api.GET('/api/v1/utilizadores/', { params: { query: { papel: 'cliente', page } } })),
  )
})

const nome = ref('')
const especie = ref<EspecieAnimal>('cao')
const raca = ref('')
const dataNascimento = ref('')
const dono = ref('')
const { campos, geral, mostrar, limpar } = useFormErrors()
const aEnviar = ref(false)

watch(animalAtual.data, (animal) => {
  if (!animal) return
  nome.value = animal.nome
  especie.value = animal.especie
  raca.value = animal.raca ?? ''
  dataNascimento.value = animal.data_nascimento ?? ''
  dono.value = String(animal.dono)
})

async function submeter() {
  limpar()
  aEnviar.value = true
  const corpo = {
    nome: nome.value,
    especie: especie.value,
    raca: raca.value,
    data_nascimento: dataNascimento.value || null,
    ...(auth.isGestor && dono.value ? { dono: Number(dono.value) } : {}),
  }
  try {
    const animal =
      props.id === undefined
        ? await unwrap(api.POST('/api/v1/animais/', { body: corpo }))
        : await unwrap(
            api.PATCH('/api/v1/animais/{id}/', { params: { path: { id: props.id } }, body: corpo }),
          )
    await router.push({ name: 'animal', params: { id: animal.id } })
  } catch (e) {
    mostrar(e)
  } finally {
    aEnviar.value = false
  }
}
</script>

<template>
  <h1>{{ editar ? 'Editar animal' : 'Novo animal' }}</h1>
  <StateView
    :loading="animalAtual.loading.value"
    :error="animalAtual.error.value"
    @retry="animalAtual.reload"
  >
    <form
      v-if="!editar || animalAtual.data.value"
      class="form"
      novalidate
      @submit.prevent="submeter"
    >
      <FormField label="Nome" :errors="campos.nome" v-slot="{ id, describedBy }">
        <input :id="id" v-model.trim="nome" name="nome" required :aria-describedby="describedBy" />
      </FormField>
      <FormField label="Espécie" :errors="campos.especie" v-slot="{ id, describedBy }">
        <select :id="id" v-model="especie" name="especie" :aria-describedby="describedBy">
          <option value="cao">Cão</option>
          <option value="gato">Gato</option>
          <option value="ave">Ave</option>
          <option value="roedor">Roedor</option>
          <option value="reptil">Réptil</option>
          <option value="outro">Outro</option>
        </select>
      </FormField>
      <FormField label="Raça" :errors="campos.raca" v-slot="{ id, describedBy }">
        <input :id="id" v-model.trim="raca" name="raca" :aria-describedby="describedBy" />
      </FormField>
      <FormField
        label="Data de nascimento"
        :errors="campos.data_nascimento"
        v-slot="{ id, describedBy }"
      >
        <input
          :id="id"
          v-model="dataNascimento"
          name="data_nascimento"
          type="date"
          :aria-describedby="describedBy"
        />
      </FormField>
      <FormField
        v-if="auth.isGestor"
        label="Dono"
        :errors="campos.dono"
        v-slot="{ id, describedBy }"
      >
        <StateView
          :loading="clientes.loading.value"
          :error="clientes.error.value"
          :empty="clientes.data.value?.length === 0"
          empty-text="Não há clientes disponíveis."
          @retry="clientes.reload"
        >
          <select :id="id" v-model="dono" name="dono" required :aria-describedby="describedBy">
            <option value="">Escolha um cliente</option>
            <option
              v-for="cliente in clientes.data.value"
              :key="cliente.id"
              :value="String(cliente.id)"
            >
              {{ cliente.nome }} ({{ cliente.username }})
            </option>
          </select>
        </StateView>
      </FormField>
      <p v-if="geral" class="error geral" role="alert">{{ geral }}</p>
      <button type="submit" :disabled="aEnviar">{{ aEnviar ? 'A guardar…' : 'Guardar' }}</button>
    </form>
  </StateView>
</template>
