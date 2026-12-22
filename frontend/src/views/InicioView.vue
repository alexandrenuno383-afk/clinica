<script setup lang="ts">
import { computed } from 'vue'
import { menuPara } from '@/menu'
import { useAuthStore } from '@/stores/auth'

const auth = useAuthStore()
const nome = computed(() => auth.user?.nome || auth.user?.username || 'bem-vindo')
const descricoes: Record<string, string> = {
  Animais: 'Consulte informação e acompanhe os seus animais.',
  Serviços: 'Explore os cuidados e serviços disponíveis na clínica.',
  Veterinários: 'Conheça a equipa e as respetivas especialidades.',
  Consultas: 'Consulte a agenda e acompanhe cada atendimento.',
  'Assistente IA': 'Pergunte sobre dados da clínica disponíveis ao seu papel.',
  'Nova consulta': 'Marque um atendimento para o seu animal.',
  Pagamentos: 'Consulte os pagamentos associados às consultas.',
  'Gerir pagamentos': 'Confirme ou atualize pagamentos pendentes.',
  'Registos clínicos': 'Aceda ao histórico clínico dos animais.',
  Horários: 'Consulte ou faça a gestão dos horários da equipa.',
}
const atalhos = computed(() =>
  menuPara(auth.papel)
    .filter((item) => item.label !== 'Início')
    .map((item) => ({
      ...item,
      descricao: descricoes[item.label] ?? 'Aceda a esta área da clínica.',
    })),
)
const saudacao = computed(() => {
  if (auth.isGestor) return 'A clínica, sob o seu cuidado.'
  if (auth.isVeterinario) return 'A sua equipa e os seus pacientes.'
  return 'A saúde do seu animal, mais perto.'
})
</script>

<template>
  <section class="welcome-banner">
    <div class="welcome-copy">
      <p class="eyebrow">O SEU ESPAÇO DE CUIDADO</p>
      <h1>Olá, {{ nome }}.</h1>
      <p class="welcome-message">{{ saudacao }}</p>
      <p class="welcome-detail">
        Consulte informação, acompanhe atendimentos e encontre rapidamente o que precisa.
      </p>
      <span class="role-chip"><span class="role-chip-dot" /> Sessão de {{ auth.papel }}</span>
    </div>
    <div class="welcome-art" aria-hidden="true">
      <span class="art-orbit orbit-one" />
      <span class="art-orbit orbit-two" />
      <span class="art-spark spark-one">✦</span>
      <span class="art-spark spark-two">✦</span>
      <span class="art-paw">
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
      <div class="art-note">
        <span class="art-note-mark">+</span><span>Bem-estar<br />em primeiro lugar</span>
      </div>
    </div>
  </section>

  <section class="shortcut-section" aria-labelledby="atalhos-titulo">
    <div class="section-heading">
      <div>
        <p class="eyebrow">ACESSO RÁPIDO</p>
        <h2 id="atalhos-titulo">Como podemos ajudar?</h2>
      </div>
      <p>Escolha uma área para continuar.</p>
    </div>

    <div v-if="atalhos.length" class="shortcut-grid">
      <RouterLink
        v-for="(item, index) in atalhos"
        :key="item.label"
        :to="item.to"
        class="shortcut-card"
      >
        <span class="shortcut-icon" :class="`shortcut-icon-${index % 4}`" aria-hidden="true">
          {{ item.label.slice(0, 2).toLocaleUpperCase('pt-PT') }}
        </span>
        <span class="shortcut-arrow" aria-hidden="true">↗</span>
        <h3>{{ item.label }}</h3>
        <p>{{ item.descricao }}</p>
      </RouterLink>
    </div>
  </section>
</template>
