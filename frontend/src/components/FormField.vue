<script setup lang="ts">
import { useId } from 'vue'

/**
 * Um campo de formulário com o rótulo e, ao lado, os erros que a API devolveu
 * para esse campo (`errors.<campo>` do problem+json). O input vem no slot e
 * recebe `id` e `invalid` para ligar o <label> e o aria-describedby.
 */
defineProps<{ label: string; errors?: string[] }>()

const id = useId()
const errosId = `${id}-erros`
</script>

<template>
  <div class="field" :class="{ invalid: errors?.length }">
    <label :for="id">{{ label }}</label>
    <slot
      :id="id"
      :invalid="!!errors?.length"
      :described-by="errors?.length ? errosId : undefined"
    />
    <ul v-if="errors?.length" :id="errosId" class="field-errors error" role="alert">
      <li v-for="msg in errors" :key="msg">{{ msg }}</li>
    </ul>
  </div>
</template>

<style scoped>
.field {
  display: flex;
  flex-direction: column;
  gap: 0.25rem;
  margin-bottom: 0.75rem;
}

.field-errors {
  margin: 0;
  padding: 0;
  list-style: none;
  font-size: 0.9rem;
}

.invalid :slotted(input),
.invalid :slotted(select),
.invalid :slotted(textarea) {
  border-color: #b00020;
}
</style>
