<script setup lang="ts">
import { ref, watch } from 'vue'
import { useRouter } from 'vue-router'
import { instalacao, instalar, online } from '@/pwa'
import { nextPath } from '@/router/next'
import { useAuthStore } from '@/stores/auth'

const auth = useAuthStore()
const router = useRouter()
const aTentar = ref(false)

/** Abriu sem conseguir falar com a API: retoma a sessão guardada e o ecrã pedido. */
async function retomar() {
  if (!auth.porRetomar || aTentar.value) return
  aTentar.value = true
  await auth.restore()
  aTentar.value = false
  if (auth.isLoggedIn) await router.replace(nextPath(router.currentRoute.value.query.next))
}

watch(online, (ligado) => {
  if (ligado) retomar()
})
</script>

<template>
  <p v-if="!online" class="sem-ligacao" role="status">
    <strong>Sem ligação à internet.</strong> Os dados da clínica não ficam guardados neste
    dispositivo: voltam a aparecer quando a ligação regressar.
  </p>
  <!-- onLine só diz que há rede, não que o servidor responde -->
  <p v-else-if="auth.porRetomar || aTentar" class="sem-ligacao" role="status">
    <strong>Não foi possível contactar a clínica.</strong> A sua sessão continua guardada.
    <button type="button" class="button-secondary" :disabled="aTentar" @click="retomar">
      Tentar de novo
    </button>
  </p>
  <p v-if="instalacao" class="instalar">
    <button type="button" class="button-secondary" @click="instalar">Instalar a aplicação</button>
  </p>
</template>

<style scoped>
.sem-ligacao {
  padding: 0.75rem 1rem;
  border-radius: 10px;
  background: var(--warning-soft);
  color: var(--warning);
}

.instalar {
  text-align: right;
}
</style>
