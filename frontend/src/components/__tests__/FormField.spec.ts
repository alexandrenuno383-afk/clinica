import { describe, expect, it } from 'vitest'
import { mount } from '@vue/test-utils'
import { defineComponent } from 'vue'
import { ApiError } from '@/api/client'
import { useFormErrors } from '@/composables/useFormErrors'
import FormField from '../FormField.vue'

// Um formulário mínimo: um campo "motivo" e a mensagem geral, ligados ao useFormErrors.
const Formulario = defineComponent({
  components: { FormField },
  setup() {
    return useFormErrors()
  },
  template: `
    <form>
      <FormField label="Motivo" :errors="campos.motivo" v-slot="{ id, describedBy }">
        <input :id="id" :aria-describedby="describedBy" />
      </FormField>
      <p v-if="geral" class="geral">{{ geral }}</p>
    </form>`,
})

describe('FormField + useFormErrors', () => {
  it('sem erros: só o rótulo ligado ao input', () => {
    const w = mount(FormField, {
      props: { label: 'Motivo' },
      slots: { default: `<template #default="{ id }"><input :id="id" /></template>` },
    })
    const id = w.find('input').attributes('id')
    expect(w.find('label').attributes('for')).toBe(id)
    expect(w.find('[role="alert"]').exists()).toBe(false)
  })

  it('um 400 da API põe a mensagem ao lado do campo e o non_field_errors em cima', async () => {
    const w = mount(Formulario)
    const erro = new ApiError(400, {
      status: 400,
      detail: 'Os dados enviados não são válidos.',
      errors: { motivo: ['Este campo é obrigatório.'], non_field_errors: ['Animal arquivado.'] },
    })
    ;(w.vm as unknown as ReturnType<typeof useFormErrors>).mostrar(erro)
    await w.vm.$nextTick()

    const erros = w.find('[role="alert"]')
    expect(erros.text()).toBe('Este campo é obrigatório.')
    expect(w.find('input').attributes('aria-describedby')).toBe(erros.attributes('id'))
    expect(w.find('.geral').text()).toBe('Animal arquivado.')
  })

  it('um 409 não é de nenhum campo: vai só para a mensagem geral', async () => {
    const w = mount(Formulario)
    const vm = w.vm as unknown as ReturnType<typeof useFormErrors>
    vm.mostrar(new ApiError(409, { status: 409, detail: 'Horário ocupado.' }))
    await w.vm.$nextTick()
    expect(w.find('[role="alert"]').exists()).toBe(false)
    expect(w.find('.geral').text()).toBe('Horário ocupado.')
  })
})
