<script setup lang="ts">
import { computed } from 'vue'
import { RouterLink, RouterView, useRouter } from 'vue-router'
import { menuPara } from '@/menu'
import EstadoPwa from '@/components/EstadoPwa.vue'
import { useAuthStore } from '@/stores/auth'

const auth = useAuthStore()
const router = useRouter()
const itens = computed(() => menuPara(auth.papel))
const nome = computed(() => auth.user?.nome || auth.user?.username || 'Utilizador')
const iniciais = computed(() => nome.value.slice(0, 1).toLocaleUpperCase('pt-PT'))
const papelLabel = computed(() => {
  const labels = { cliente: 'Cliente', veterinario: 'Veterinário', gestor: 'Gestor' }
  return auth.papel ? labels[auth.papel] : ''
})

function abreviatura(label: string) {
  const iniciaisMenu: Record<string, string> = {
    Início: 'IN',
    Animais: 'AN',
    Serviços: 'SV',
    Veterinários: 'VT',
    Consultas: 'CO',
    'Assistente IA': 'IA',
    'Nova consulta': 'NC',
    Pagamentos: 'PG',
    'Gerir pagamentos': 'GP',
    'Registos clínicos': 'RC',
    Horários: 'HO',
  }
  return iniciaisMenu[label] ?? label.slice(0, 2).toLocaleUpperCase('pt-PT')
}

async function logout() {
  await auth.logout()
  await router.push({ name: 'login' })
}
</script>

<template>
  <div class="app-shell" :class="{ 'public-shell': !auth.isLoggedIn }">
    <aside v-if="auth.isLoggedIn" class="sidebar">
      <RouterLink class="brand" :to="{ name: 'inicio' }" aria-label="Clínica Veterinária — início">
        <span class="brand-mark" aria-hidden="true">
          <svg viewBox="0 0 40 40" fill="none">
            <ellipse cx="10.5" cy="13" rx="3.4" ry="4.3" />
            <ellipse cx="18.8" cy="9.5" rx="3.4" ry="4.3" />
            <ellipse cx="27.4" cy="11.5" rx="3.4" ry="4.3" />
            <ellipse cx="33" cy="18" rx="3.2" ry="4" />
            <path
              d="M20.4 18.1c-5.1 0-10.2 6.2-9 11.1.7 2.9 3.5 3.7 6.2 2.4 1.8-.9 3.8-.9 5.7 0 2.8 1.3 5.5.5 6.2-2.4 1.2-4.9-3.9-11.1-9.1-11.1Z"
            />
          </svg>
        </span>
        <span class="brand-copy">
          <strong>Clínica Vet</strong>
          <small>Cuidado que se sente</small>
        </span>
      </RouterLink>

      <p class="nav-caption">ESPAÇO CLÍNICO</p>
      <nav class="side-nav" aria-label="Navegação principal">
        <RouterLink v-for="item in itens" :key="item.label" :to="item.to" class="nav-link">
          <span class="nav-mark" aria-hidden="true">{{ abreviatura(item.label) }}</span>
          <span>{{ item.label }}</span>
          <span v-if="item.label === 'Início'" class="nav-indicator" aria-hidden="true" />
        </RouterLink>
      </nav>

      <div class="sidebar-note">
        <span class="online-dot" aria-hidden="true" />
        <div>
          <strong>Portal da clínica</strong>
          <small>Atendimento organizado</small>
        </div>
      </div>
    </aside>

    <div class="app-main">
      <header class="topbar">
        <RouterLink v-if="!auth.isLoggedIn" class="brand public-brand" to="/login">
          <span class="brand-mark" aria-hidden="true">
            <svg viewBox="0 0 40 40" fill="none">
              <ellipse cx="10.5" cy="13" rx="3.4" ry="4.3" />
              <ellipse cx="18.8" cy="9.5" rx="3.4" ry="4.3" />
              <ellipse cx="27.4" cy="11.5" rx="3.4" ry="4.3" />
              <ellipse cx="33" cy="18" rx="3.2" ry="4" />
              <path
                d="M20.4 18.1c-5.1 0-10.2 6.2-9 11.1.7 2.9 3.5 3.7 6.2 2.4 1.8-.9 3.8-.9 5.7 0 2.8 1.3 5.5.5 6.2-2.4 1.2-4.9-3.9-11.1-9.1-11.1Z"
              />
            </svg>
          </span>
          <span class="brand-copy"
            ><strong>Clínica Vet</strong><small>Cuidado que se sente</small></span
          >
        </RouterLink>

        <div v-else class="topbar-context">
          <span class="topbar-overline">PORTAL DE SAÚDE ANIMAL</span>
          <strong>Um espaço para cuidar melhor.</strong>
        </div>

        <div v-if="auth.isLoggedIn" class="topbar-actions">
          <div class="user-card">
            <span class="user-avatar" aria-hidden="true">{{ iniciais }}</span>
            <span class="user-copy"
              ><strong>{{ nome }}</strong
              ><small>{{ papelLabel }}</small></span
            >
          </div>
          <button class="button-quiet logout-button" type="button" @click="logout">
            <span aria-hidden="true">↗</span> Sair
          </button>
        </div>
        <RouterLink v-else class="topbar-login" to="/login"
          >Área reservada <span aria-hidden="true">→</span></RouterLink
        >
      </header>

      <main id="conteudo" class="page-content">
        <EstadoPwa />
        <RouterView />
      </main>

      <footer class="app-footer">
        <span>Clínica Vet</span>
        <span>Bem-estar animal, em cada detalhe.</span>
      </footer>
    </div>
  </div>
</template>
