import './assets/main.css'

import { createApp } from 'vue'
import { createPinia } from 'pinia'

import App from './App.vue'
import router from './router'
import { authHooks } from './api/client'
import { useAuthStore } from './stores/auth'
import { iniciarPwa } from './pwa'

iniciarPwa()

async function bootstrap() {
  const app = createApp(App)
  app.use(createPinia())

  const auth = useAuthStore()
  // A renovação falhou a meio da sessão (refresh expirado ou na blacklist).
  authHooks.onExpired = () => {
    auth.clear()
    const current = router.currentRoute.value
    if (!current.meta.public) {
      router.push({ name: 'login', query: { next: current.fullPath } })
    }
  }

  // Com um refresh guardado, renova o access e carrega /me/ antes do primeiro ecrã,
  // para o guard já saber se há sessão (F5 em /consultas não vai parar a /login).
  await auth.restore()

  app.use(router)
  await router.isReady()
  app.mount('#app')
}

bootstrap()
