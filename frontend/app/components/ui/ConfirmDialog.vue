<script setup lang="ts">
// Modal de confirmação reutilizável para ações destrutivas ou críticas.
defineProps<{
  modelValue: boolean
  title: string
  message: string
  confirmLabel?: string
  danger?: boolean
  loading?: boolean
}>()
const emit = defineEmits<{ 'update:modelValue': [value: boolean]; confirm: [] }>()
</script>

<template>
  <UiModal :model-value="modelValue" :title="title" @update:model-value="emit('update:modelValue', $event)">
    <p style="color: var(--color-text-muted); margin: 0">{{ message }}</p>
    <template #footer>
      <VBtn class="hub-action-button" color="secondary" variant="outlined" type="button" @click="emit('update:modelValue', false)">Cancelar</VBtn>
      <VBtn
        class="hub-action-button"
        :color="danger ? 'error' : 'primary'"
        variant="flat"
        :disabled="loading"
        @click="emit('confirm')"
      >
        {{ loading ? 'Aguarde...' : (confirmLabel || 'Confirmar') }}
      </VBtn>
    </template>
  </UiModal>
</template>
