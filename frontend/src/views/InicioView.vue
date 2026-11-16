<script setup lang="ts">
import { computed } from 'vue'
import { menuPara } from '@/menu'
import { useAuthStore } from '@/stores/auth'

const auth = useAuthStore()
const atalhos = computed(() => menuPara(auth.papel).filter((item) => item.label !== 'Início'))
</script>

<template>
  <h1>Olá, {{ auth.user?.nome || auth.user?.username }}</h1>
  <p>
    Entrou como <strong>{{ auth.papel }}</strong
    >.
  </p>
  <ul v-if="atalhos.length">
    <li v-for="item in atalhos" :key="item.label">
      <RouterLink :to="item.to">{{ item.label }}</RouterLink>
    </li>
  </ul>
</template>
