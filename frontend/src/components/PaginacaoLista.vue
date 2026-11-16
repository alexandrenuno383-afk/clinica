<script setup lang="ts">
import { computed } from 'vue'

/** Anterior / seguinte de uma lista paginada do DRF (page no URL, PAGE_SIZE = 20). */
const props = withDefaults(defineProps<{ page: number; count: number; pageSize?: number }>(), {
  pageSize: 20,
})
const emit = defineEmits<{ ir: [page: number] }>()

const total = computed(() => Math.max(1, Math.ceil(props.count / props.pageSize)))
</script>

<template>
  <nav v-if="total > 1" class="paginacao" aria-label="Paginação">
    <button type="button" :disabled="page <= 1" @click="emit('ir', page - 1)">‹ Anterior</button>
    <span>Página {{ page }} de {{ total }} ({{ count }})</span>
    <button type="button" :disabled="page >= total" @click="emit('ir', page + 1)">
      Seguinte ›
    </button>
  </nav>
</template>

<style scoped>
.paginacao {
  display: flex;
  gap: 1rem;
  align-items: center;
  margin-top: 1rem;
}
</style>
