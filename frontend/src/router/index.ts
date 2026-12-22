import { createRouter, createWebHistory, type RouteLocationNormalized } from 'vue-router'
import { useAuthStore } from '@/stores/auth'
import type { Papel } from '@/types'
import InicioView from '@/views/InicioView.vue'

declare module 'vue-router' {
  interface RouteMeta {
    /** Rota sem sessão (login, 404). Por omissão TODAS as rotas são privadas. */
    public?: boolean
    /** Só estes papéis abrem o ecrã (a API recusa na mesma; isto só evita um ecrã vazio). */
    papeis?: Papel[]
  }
}

const router = createRouter({
  history: createWebHistory(import.meta.env.BASE_URL),
  routes: [
    { path: '/', name: 'inicio', component: InicioView },
    {
      path: '/login',
      name: 'login',
      meta: { public: true },
      component: () => import('@/views/LoginView.vue'),
    },
    {
      path: '/assistente',
      name: 'assistente',
      component: () => import('@/views/AssistenteView.vue'),
    },
    {
      path: '/registo',
      name: 'registo-conta',
      meta: { public: true },
      component: () => import('@/views/RegistoContaView.vue'),
    },
    // N1 (Nuno): catálogo e animais
    { path: '/animais', name: 'animais', component: () => import('@/views/animais/AnimaisView.vue') },
    { path: '/animais/novo', name: 'animal-novo', component: () => import('@/views/animais/AnimalFormView.vue'), meta: { papeis: ['cliente', 'gestor'] } },
    { path: '/animais/:id(\\d+)/editar', name: 'animal-editar', props: (route) => ({ id: Number(route.params.id) }), component: () => import('@/views/animais/AnimalFormView.vue'), meta: { papeis: ['cliente', 'gestor'] } },
    { path: '/animais/:id(\\d+)', name: 'animal', props: (route) => ({ id: Number(route.params.id) }), component: () => import('@/views/animais/AnimalDetalheView.vue') },
    { path: '/servicos', name: 'servicos', component: () => import('@/views/catalogo/ServicosView.vue') },
    { path: '/servicos/:id(\\d+)', name: 'servico', props: (route) => ({ id: Number(route.params.id) }), component: () => import('@/views/catalogo/ServicoDetalheView.vue') },
    { path: '/veterinarios', name: 'veterinarios', component: () => import('@/views/catalogo/VeterinariosView.vue') },
    { path: '/veterinarios/:id(\\d+)', name: 'veterinario', props: (route) => ({ id: Number(route.params.id) }), component: () => import('@/views/catalogo/VeterinarioDetalheView.vue') },
    // F1 (Tiago): consultas
    {
      path: '/consultas',
      name: 'consultas',
      component: () => import('@/views/consultas/ConsultasView.vue'),
    },
    {
      // A API recusa o veterinário (403); o guard evita-lhe o formulário vazio
      path: '/consultas/nova',
      name: 'consulta-nova',
      meta: { papeis: ['cliente', 'gestor'] },
      component: () => import('@/views/consultas/NovaConsultaView.vue'),
    },
    {
      // Só ids numéricos; /consultas/abc cai no 404
      path: '/consultas/:id(\\d+)',
      name: 'consulta',
      props: (route) => ({ id: Number(route.params.id) }),
      component: () => import('@/views/consultas/ConsultaDetalheView.vue'),
    },
    // N2 (Nuno): pagamentos; a gestão de estados é restrita ao gestor.
    {
      path: '/pagamentos',
      name: 'pagamentos',
      component: () => import('@/views/pagamentos/PagamentosView.vue'),
    },
    {
      path: '/pagamentos/gestao',
      name: 'pagamentos-gestao',
      meta: { papeis: ['gestor'] },
      props: { gestao: true },
      component: () => import('@/views/pagamentos/PagamentosView.vue'),
    },
    // Ecrã do Tiago: registos clínicos
    {
      path: '/registos',
      name: 'registos',
      component: () => import('@/views/registos/RegistosView.vue'),
    },
    {
      // ?consulta=<id>: a consulta realizada a que o registo pertence
      path: '/registos/novo',
      name: 'registo-novo',
      meta: { papeis: ['veterinario'] },
      component: () => import('@/views/registos/RegistoFormView.vue'),
    },
    {
      path: '/registos/:id(\\d+)',
      name: 'registo',
      props: (route) => ({ id: Number(route.params.id) }),
      component: () => import('@/views/registos/RegistoDetalheView.vue'),
    },
    {
      path: '/registos/:id(\\d+)/editar',
      name: 'registo-editar',
      meta: { papeis: ['veterinario'] },
      props: (route) => ({ id: Number(route.params.id) }),
      component: () => import('@/views/registos/RegistoFormView.vue'),
    },
    // N5 (Nuno): leitura dos horários para todos os papéis autenticados.
    { path: '/horarios', name: 'horarios', component: () => import('@/views/horarios/HorariosView.vue') },
    { path: '/horarios/novo', name: 'horario-novo', meta: { papeis: ['veterinario', 'gestor'] }, component: () => import('@/views/horarios/HorarioFormView.vue') },
    { path: '/horarios/:id(\\d+)/editar', name: 'horario-editar', meta: { papeis: ['veterinario', 'gestor'] }, props: (route) => ({ id: Number(route.params.id) }), component: () => import('@/views/horarios/HorarioFormView.vue') },
    {
      path: '/sem-permissao',
      name: 'sem-permissao',
      component: () => import('@/views/SemPermissaoView.vue'),
    },
    {
      path: '/:pathMatch(.*)*',
      name: 'nao-encontrado',
      meta: { public: true },
      component: () => import('@/views/NaoEncontradoView.vue'),
    },
  ],
})

/**
 * Guard global: privado por omissão (esquecer o meta numa rota nova não a deixa aberta).
 * Sem sessão → /login?next=<rota pedida>; com sessão mas sem o papel → /sem-permissao.
 */
export function guard(to: RouteLocationNormalized) {
  const auth = useAuthStore()
  if (to.meta.public) {
    return ['login', 'registo-conta'].includes(String(to.name)) && auth.isLoggedIn
      ? { name: 'inicio' }
      : true
  }
  if (!auth.isLoggedIn) return { name: 'login', query: { next: to.fullPath } }
  if (to.meta.papeis && !(auth.papel && to.meta.papeis.includes(auth.papel))) {
    return { name: 'sem-permissao' }
  }
  return true
}

router.beforeEach(guard)

export default router
