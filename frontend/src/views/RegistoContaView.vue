<script setup lang="ts">
import { ref } from 'vue'
import { RouterLink, useRouter } from 'vue-router'
import { api, ApiError, unwrap } from '@/api/client'

const router = useRouter()
const nome = ref('')
const username = ref('')
const email = ref('')
const password = ref('')
const confirmacao = ref('')
const submitting = ref(false)
const error = ref<string | null>(null)
const fieldErrors = ref<Record<string, string[]>>({})

async function submit() {
  error.value = null
  fieldErrors.value = {}

  if (password.value !== confirmacao.value) {
    fieldErrors.value = { password_confirmacao: ['As passwords não coincidem.'] }
    return
  }

  submitting.value = true
  try {
    await unwrap(
      api.POST('/api/v1/auth/registo/', {
        body: {
          nome: nome.value.trim(),
          username: username.value.trim(),
          email: email.value.trim(),
          password: password.value,
        },
      }),
    )
    await router.push({ name: 'login', query: { registado: '1' } })
  } catch (e) {
    if (e instanceof ApiError && Object.keys(e.fieldErrors).length) {
      fieldErrors.value = e.fieldErrors
    } else if (e instanceof ApiError && e.status === 429) {
      error.value = 'Foram feitos demasiados registos. Tente novamente dentro de alguns minutos.'
    } else {
      error.value = e instanceof Error ? e.message : 'Não foi possível criar a conta.'
    }
  } finally {
    submitting.value = false
  }
}

function erros(campo: string) {
  return fieldErrors.value[campo] ?? []
}
</script>

<template>
  <section class="login-layout register-layout">
    <div class="login-story">
      <div class="login-story-content">
        <p class="eyebrow">CUIDADO PARA TODAS AS PATAS</p>
        <h1>O bem-estar do seu animal começa aqui.</h1>
        <p>
          Crie uma conta de cliente para acompanhar animais, consultas e pagamentos num só lugar.
        </p>
        <div class="login-promise"><span>✦</span> Conta segura. Acompanhamento próximo.</div>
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

    <div class="login-panel register-panel">
      <div class="login-heading">
        <p class="eyebrow">NOVO CLIENTE</p>
        <h2>Criar conta</h2>
        <p>Preencha os seus dados para aceder ao portal.</p>
      </div>

      <form class="form login-form register-form" @submit.prevent="submit">
        <label for="nome">Nome completo</label>
        <input id="nome" v-model.trim="nome" name="nome" autocomplete="name" required />
        <ul v-if="erros('nome').length" class="field-errors" role="alert">
          <li v-for="msg in erros('nome')" :key="msg">{{ msg }}</li>
        </ul>

        <label for="username">Nome de utilizador</label>
        <input
          id="username"
          v-model.trim="username"
          name="username"
          autocomplete="username"
          required
        />
        <ul v-if="erros('username').length" class="field-errors" role="alert">
          <li v-for="msg in erros('username')" :key="msg">{{ msg }}</li>
        </ul>

        <label for="email">E-mail</label>
        <input
          id="email"
          v-model.trim="email"
          name="email"
          type="email"
          autocomplete="email"
          required
        />
        <ul v-if="erros('email').length" class="field-errors" role="alert">
          <li v-for="msg in erros('email')" :key="msg">{{ msg }}</li>
        </ul>

        <label for="password">Password</label>
        <input
          id="password"
          v-model="password"
          name="password"
          type="password"
          autocomplete="new-password"
          minlength="12"
          required
        />
        <p class="hint register-hint">
          Use pelo menos 12 caracteres. Evite passwords comuns ou parecidas com o utilizador.
        </p>
        <ul v-if="erros('password').length" class="field-errors" role="alert">
          <li v-for="msg in erros('password')" :key="msg">{{ msg }}</li>
        </ul>

        <label for="password-confirmacao">Confirmar password</label>
        <input
          id="password-confirmacao"
          v-model="confirmacao"
          name="password_confirmacao"
          type="password"
          autocomplete="new-password"
          minlength="12"
          required
        />
        <ul v-if="erros('password_confirmacao').length" class="field-errors" role="alert">
          <li v-for="msg in erros('password_confirmacao')" :key="msg">{{ msg }}</li>
        </ul>

        <p v-if="error" class="error login-error" role="alert">{{ error }}</p>
        <button class="button-primary login-submit" type="submit" :disabled="submitting">
          {{ submitting ? 'A criar conta…' : 'Criar conta de cliente' }}
          <span aria-hidden="true">→</span>
        </button>
      </form>

      <p class="login-register-link">
        Já tem conta? <RouterLink :to="{ name: 'login' }">Iniciar sessão</RouterLink>
      </p>
      <p class="register-role-note">O registo público cria apenas contas de cliente.</p>
    </div>
  </section>
</template>
