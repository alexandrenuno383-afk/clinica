<script setup lang="ts">
import { computed } from 'vue'
import { mensagemDeErro } from '@/api/erros'

/**
 * Os quatro estados de um ecrã que carrega dados: loading · error (com Retry) ·
 * empty · data. O slot por omissão só aparece quando há dados.
 */
const props = withDefaults(
  defineProps<{
    loading: boolean
    error: unknown
    empty?: boolean
    emptyText?: string
  }>(),
  { empty: false, emptyText: 'Sem resultados.' },
)

defineEmits<{ retry: [] }>()

const mensagem = computed(() => (props.error ? mensagemDeErro(props.error) : ''))
</script>

<template>
  <div v-if="loading" class="state state-loading" role="status">
    <span class="state-spinner" aria-hidden="true" />
    <span>A carregar…</span>
  </div>
  <div v-else-if="error" class="state state-error" role="alert">
    <span class="state-symbol" aria-hidden="true">!</span>
    <div class="state-copy">
      <strong>Não foi possível carregar esta informação</strong>
      <p class="error">{{ mensagem }}</p>
      <button class="button-secondary" type="button" @click="$emit('retry')">Tentar de novo</button>
    </div>
  </div>
  <div v-else-if="empty" class="state state-empty">
    <span class="state-symbol state-symbol-soft" aria-hidden="true">✦</span>
    <div class="state-copy"><strong>Ainda sem resultados</strong><p>{{ emptyText }}</p></div>
  </div>
  <slot v-else />
</template>

<style scoped>
.state {
  padding: 1rem;
  border: 1px dashed #bbb;
  border-radius: 6px;
}

.state-error {
  border-color: #b00020;
}
</style>
