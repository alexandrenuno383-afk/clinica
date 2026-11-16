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
  <p v-if="loading" class="state state-loading" role="status">A carregar…</p>
  <div v-else-if="error" class="state state-error" role="alert">
    <p class="error">{{ mensagem }}</p>
    <button type="button" @click="$emit('retry')">Tentar de novo</button>
  </div>
  <p v-else-if="empty" class="state state-empty">{{ emptyText }}</p>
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
