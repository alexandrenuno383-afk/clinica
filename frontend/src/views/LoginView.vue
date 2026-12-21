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
  <section class="login-layout">
    <div class="login-story">
      <div class="login-story-content">
        <p class="eyebrow">CUIDADO PARA TODAS AS PATAS</p>
        <h1>Saúde e carinho, em cada visita.</h1>
        <p>
          Um espaço simples para acompanhar consultas, equipa clínica e o bem-estar de cada animal.
        </p>
        <div class="login-promise"><span>✦</span> Cuidado próximo. Informação clara.</div>
      </div>
      <div class="login-paw" aria-hidden="true">
        <svg viewBox="0 0 40 40" fill="none">
          <ellipse cx="10.5" cy="13" rx="3.4" ry="4.3" />
          <ellipse cx="18.8" cy="9.5" rx="3.4" ry="4.3" />
          <ellipse cx="27.4" cy="11.5" rx="3.4" ry="4.3" />
          <ellipse cx="33" cy="18" rx="3.2" ry="4" />
          <path
            d="M20.4 18.1c-5.1 0-10.2 6.2-9 11.1.7 2.9 3.5 3.7 6.2 2.4 1.8-.9 3.8-.9 5.7 0 2.8 1.3 5.5.5 6.2-2.4 1.2-4.9-3.9-11.1-9.1-11.1Z"
          />
        </svg>
      </div>
    </div>

    <div class="login-panel">
      <div class="login-heading">
        <p class="eyebrow">BEM-VINDO DE VOLTA</p>
        <h2>Entrar</h2>
        <p>Inicie sessão para aceder ao portal da clínica.</p>
      </div>

      <p v-if="route.query.registado === '1'" class="ok login-success" role="status">
        Conta criada com sucesso. Já pode iniciar sessão.
      </p>

      <form class="form login-form" @submit.prevent="submit">
        <label for="username">Utilizador</label>
        <input
          id="username"
          v-model.trim="username"
          name="username"
          autocomplete="username"
          placeholder="O seu nome de utilizador"
          required
        />
        <label for="password">Password</label>
        <input
          id="password"
          v-model="password"
          name="password"
          type="password"
          autocomplete="current-password"
          placeholder="A sua password"
          required
        />
        <p v-if="error" class="error login-error" role="alert">{{ error }}</p>
        <button class="button-primary login-submit" type="submit" :disabled="submitting">
          {{ submitting ? 'A entrar…' : 'Entrar no portal' }}
          <span aria-hidden="true">→</span>
        </button>
      </form>

      <div class="demo-note">
        <span class="demo-note-icon" aria-hidden="true">i</span>
        <p>
          <strong>Ambiente de demonstração</strong><br />Use uma das contas de demonstração do
          projeto.
        </p>
      </div>
      <p class="login-register-link">
        Ainda não tem conta?
        <RouterLink :to="{ name: 'registo-conta' }">Criar conta de cliente</RouterLink>
      </p>
    </div>
  </section>
</template>
