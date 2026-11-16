<script setup lang="ts">
import { computed } from 'vue'
import { RouterLink, RouterView, useRouter } from 'vue-router'
import { menuPara } from '@/menu'
import { useAuthStore } from '@/stores/auth'

const auth = useAuthStore()
const router = useRouter()
const itens = computed(() => menuPara(auth.papel))

async function logout() {
  await auth.logout()
  await router.push({ name: 'login' })
}
</script>

<template>
  <header>
    <nav aria-label="Principal">
      <template v-if="auth.isLoggedIn">
        <RouterLink v-for="item in itens" :key="item.label" :to="item.to">
          {{ item.label }}
        </RouterLink>
        <span class="spacer" />
        <span class="user">{{ auth.user?.username }} ({{ auth.papel }})</span>
        <button type="button" @click="logout">Sair</button>
      </template>
      <template v-else>
        <strong class="user">Clínica Veterinária</strong>
        <span class="spacer" />
        <RouterLink to="/login">Entrar</RouterLink>
      </template>
    </nav>
  </header>
  <main>
    <RouterView />
  </main>
</template>

<style scoped>
header {
  background: #1f3b4d;
  padding: 0.75rem 1rem;
}

nav {
  max-width: 960px;
  margin: 0 auto;
  display: flex;
  flex-wrap: wrap;
  gap: 1rem;
  align-items: center;
}

nav a,
.user {
  color: #fff;
}

nav a.router-link-exact-active {
  font-weight: bold;
}

.spacer {
  flex: 1;
}
</style>
