<script setup lang="ts">
import { ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { ApiError } from '@/api/client'
import { nextPath } from '@/router/next'
import { useAuthStore } from '@/stores/auth'

const auth = useAuthStore()
const route = useRoute()
const router = useRouter()

const username = ref('')
const password = ref('')
const submitting = ref(false)
const error = ref<string | null>(null)

function messageFor(e: unknown): string {
  if (e instanceof ApiError) {
    if (e.status === 401) return 'Utilizador ou password errados (ou conta desativada).'
    if (e.status === 429) return 'Demasiadas tentativas: espere um minuto.'
    if (e.status === 400) return 'Preencha o utilizador e a password.'
    return `Erro no servidor (${e.status}).`
  }
  return 'Não foi possível contactar o servidor.'
}

async function submit() {
  submitting.value = true
  error.value = null
  try {
    await auth.login(username.value, password.value)
    await router.push(nextPath(route.query.next))
  } catch (e) {
    error.value = messageFor(e)
  } finally {
    submitting.value = false
  }
}
</script>

<template>
  <h1>Entrar</h1>
  <form class="form" @submit.prevent="submit">
    <label>
      Utilizador
      <input v-model.trim="username" name="username" autocomplete="username" required />
    </label>
    <label>
      Password
      <input
        v-model="password"
        name="password"
        type="password"
        autocomplete="current-password"
        required
      />
    </label>
    <p v-if="error" class="error" role="alert">{{ error }}</p>
    <button type="submit" :disabled="submitting">
      {{ submitting ? 'A entrar…' : 'Entrar' }}
    </button>
  </form>
  <p class="hint">Contas de demonstração (seed): gestor, vet.ana, cliente.maria · demo-pass-2026</p>
</template>
