<script setup lang="ts">
import { ref } from 'vue'
import { api, unwrap } from '@/api/client'
import { useAuthStore } from '@/stores/auth'

const auth = useAuthStore()
const pergunta = ref('')
const aEnviar = ref(false)
const erro = ref<string | null>(null)
const mensagens = ref<{ papel: 'utilizador' | 'assistente'; texto: string }[]>([
  {
    papel: 'assistente',
    texto: auth.isGestor
      ? 'Olá! Posso consultar informação de gestão da clínica.'
      : auth.isVeterinario
        ? 'Olá! Posso ajudar com a sua agenda, pacientes e registos autorizados.'
        : 'Olá! Posso ajudar com os seus animais, consultas e informação autorizada.',
  },
])

async function enviar() {
  const texto = pergunta.value.trim()
  if (!texto || aEnviar.value) return

  mensagens.value.push({ papel: 'utilizador', texto })
  pergunta.value = ''
  erro.value = null
  aEnviar.value = true
  try {
    const resultado = await unwrap(api.POST('/api/v1/assistente/', { body: { pergunta: texto } }))
    mensagens.value.push({ papel: 'assistente', texto: resultado.resposta })
  } catch (e) {
    erro.value = e instanceof Error ? e.message : 'Não foi possível contactar o assistente.'
  } finally {
    aEnviar.value = false
  }
}
</script>

<template>
  <section class="assistant-page">
    <p class="eyebrow">INFORMAÇÃO DA CLÍNICA</p>
    <h1>Assistente da clínica</h1>
    <p class="assistant-intro">
      Pergunte sobre animais, consultas, horários, pagamentos, serviços, veterinários e outras áreas
      que o seu papel pode consultar.
    </p>

    <div class="assistant-card">
      <div class="assistant-messages" aria-live="polite" aria-label="Conversa com o assistente">
        <article
          v-for="(mensagem, index) in mensagens"
          :key="index"
          class="assistant-message"
          :class="`assistant-message-${mensagem.papel}`"
        >
          <span>{{ mensagem.papel === 'assistente' ? 'Clínica Vet' : 'Eu' }}</span>
          <p>{{ mensagem.texto }}</p>
        </article>
        <article v-if="aEnviar" class="assistant-message assistant-message-assistente">
          <span>Clínica Vet</span>
          <p role="status">A consultar a agenda…</p>
        </article>
      </div>

      <form class="assistant-form" @submit.prevent="enviar">
        <label for="pergunta-assistente">A sua pergunta</label>
        <textarea
          id="pergunta-assistente"
          v-model="pergunta"
          maxlength="500"
          rows="3"
          placeholder="Ex.: Quais são as minhas próximas consultas e que serviços incluem?"
          :disabled="aEnviar"
          required
        />
        <p v-if="erro" class="error" role="alert">{{ erro }}</p>
        <button type="submit" :disabled="aEnviar || !pergunta.trim()">
          {{ aEnviar ? 'A consultar…' : 'Perguntar' }}
        </button>
      </form>
      <p class="assistant-privacy">
        A informação autorizada que pedir pode ser enviada ao serviço Gemini para preparar a
        resposta. Nunca inclua palavras-passe, tokens ou chaves. Resumos clínicos não substituem a
        avaliação do veterinário.
      </p>
    </div>
  </section>
</template>

<style scoped>
.assistant-page {
  max-width: 760px;
  margin-inline: auto;
}

.assistant-page > .eyebrow {
  margin-bottom: 8px;
}

.assistant-intro {
  margin: -7px 0 22px;
  color: var(--muted);
  font-size: 13px;
}

.assistant-card {
  overflow: hidden;
  border: 1px solid var(--line);
  border-radius: var(--radius-card);
  background: var(--surface);
  box-shadow: var(--shadow-sm);
}

.assistant-messages {
  display: grid;
  max-height: 480px;
  gap: 12px;
  overflow-y: auto;
  padding: 21px;
}

.assistant-message {
  width: fit-content;
  max-width: min(88%, 560px);
  padding: 11px 14px;
  border: 1px solid #e3ebe5;
  border-radius: 14px 14px 14px 4px;
  background: #f7faf8;
}

.assistant-message-utilizador {
  justify-self: end;
  border-color: #d3e8da;
  border-radius: 14px 14px 4px;
  background: #edf7f0;
}

.assistant-message > span {
  color: var(--brand);
  font-size: 9px;
  font-weight: 800;
}

.assistant-message p {
  margin: 3px 0 0;
  color: var(--ink-soft);
  font-size: 12px;
  line-height: 1.6;
  white-space: pre-wrap;
}

.assistant-form {
  display: grid;
  gap: 9px;
  padding: 17px 21px;
  border-top: 1px solid var(--line);
  background: #fbfcfb;
}

.assistant-form label {
  color: var(--ink-soft);
  font-size: 11px;
  font-weight: 700;
}

.assistant-form button {
  justify-self: end;
}

.assistant-privacy {
  margin: 0;
  padding: 0 21px 17px;
  color: var(--muted);
  font-size: 9px;
}

@media (max-width: 520px) {
  .assistant-messages {
    padding: 14px;
  }

  .assistant-form {
    padding-inline: 14px;
  }

  .assistant-privacy {
    padding-inline: 14px;
  }
}
</style>
