<script setup lang="ts">
import type { SlaPolicy } from '~/composables/useServiceDesk'
import { CATEGORY_LABELS, PRIORITY_LABELS } from '~/types/request'

definePageMeta({ middleware: ['auth', 'admin'] })

const { listPolicies, createPolicy, updatePolicy, recalculatePolicies } = useServiceDesk()
const toast = useToast()
const items = ref<SlaPolicy[]>([])
const loading = ref(true)
const dialog = ref(false)
const saving = ref(false)
const recalculating = ref(false)

const blank = () => ({
  id: 0,
  name: '',
  service_code: null as string | null,
  priority: null as string | null,
  category: null as string | null,
  company_id: null as string | null,
  response_minutes: 60,
  resolution_minutes: 480,
  business_start_hour: 8,
  business_end_hour: 18,
  timezone: 'America/Campo_Grande',
  weekdays: '0,1,2,3,4',
  holiday_dates: [] as string[],
  is_active: true,
})
const form = reactive(blank())
const holidayText = computed({get:()=>form.holiday_dates.join("\n"),set:(value:string)=>{form.holiday_dates=value.split(/[\s,;]+/).filter(Boolean)}})

async function load() {
  loading.value = true
  try {
    items.value = await listPolicies()
  }
  catch (error) {
    toast.error(extractErrorMessage(error))
  }
  finally {
    loading.value = false
  }
}

onMounted(load)

function open(item?: SlaPolicy) {
  Object.assign(form, item ? { ...item } : blank())
  dialog.value = true
}

function hours(minutes: number) {
  return minutes < 60 ? `${minutes} min` : `${Math.round(minutes / 60 * 10) / 10} h`
}

async function save() {
  if (!form.name.trim() || saving.value)
    return

  saving.value = true
  try {
    const { id, ...body } = form
    if (id)
      await updatePolicy(id, body)
    else
      await createPolicy(body)
    dialog.value = false
    toast.success('Política de SLA salva.')
    await load()
  }
  catch (error) {
    toast.error(extractErrorMessage(error))
  }
  finally {
    saving.value = false
  }
}

async function recalculate() {
  if (recalculating.value)
    return

  recalculating.value = true
  try {
    const result = await recalculatePolicies()
    toast.success(`${result.updated} chamado(s) ativo(s) recalculado(s).`)
  }
  catch (error) {
    toast.error(extractErrorMessage(error))
  }
  finally {
    recalculating.value = false
  }
}
</script>

<template>
  <div>
    <LayoutBreadcrumbs :items="[{ label: 'Dashboard', to: '/dashboard' }, { label: 'Administração' }, { label: 'SLA' }]" />
    <div class="page-header">
      <div>
        <h1>Políticas de SLA</h1>
        <p>Defina primeira resposta e resolução por prioridade, categoria ou cliente.</p>
      </div>
      <div class="header-actions">
        <VBtn
          variant="outlined"
          color="secondary"
          class="hub-action-button"
          :loading="recalculating"
          :disabled="!items.length"
          @click="recalculate"
        >
          <UiIcon name="refresh" :size="17" />
          Recalcular chamados
        </VBtn>
        <VBtn color="primary" variant="flat" class="hub-action-button" @click="open()">
          <UiIcon name="plus" :size="17" />
          Nova política
        </VBtn>
      </div>
    </div>

    <section class="card policy-card">
      <UiEmptyState
        v-if="!loading && !items.length"
        icon="timer"
        title="Nenhuma política cadastrada"
        description="Chamados continuarão sem contagem de SLA até uma política ser criada."
      />
      <div v-else class="table-wrapper">
        <table>
          <thead>
            <tr>
              <th>Política</th>
              <th>Aplicação</th>
              <th>1ª resposta</th>
              <th>Resolução</th>
              <th>Expediente</th>
              <th>Status</th>
              <th><span class="sr-only">Ações</span></th>
            </tr>
          </thead>
          <tbody>
            <tr v-for="item in items" :key="item.id">
              <td><strong>{{ item.name }}</strong></td>
              <td>
                {{ item.priority ? PRIORITY_LABELS[item.priority as keyof typeof PRIORITY_LABELS] : 'Todas as prioridades' }} ·
                {{ item.category ? CATEGORY_LABELS[item.category as keyof typeof CATEGORY_LABELS] : 'Todas as categorias' }}
              </td>
              <td>{{ hours(item.response_minutes) }}</td>
              <td>{{ hours(item.resolution_minutes) }}</td>
              <td>{{ item.business_start_hour }}h–{{ item.business_end_hour }}h</td>
              <td><span :class="item.is_active ? 'on' : 'off'">{{ item.is_active ? 'Ativa' : 'Inativa' }}</span></td>
              <td>
                <VBtn icon variant="text" aria-label="Editar política" @click="open(item)">
                  <UiIcon name="edit" :size="16" />
                </VBtn>
              </td>
            </tr>
          </tbody>
        </table>
      </div>
    </section>

    <VDialog v-model="dialog" max-width="660">
      <VCard class="dialog-card">
        <VCardTitle>{{ form.id ? 'Editar política' : 'Nova política de SLA' }}</VCardTitle>
        <VCardText class="form">
          <VTextField v-model="form.name" label="Nome" maxlength="120" />
          <div class="row">
            <VSelect v-model="form.service_code" label="Serviço Nexotiva" clearable :items="['NX.001','NX.002','NX.003','NX.004','NX.005']"/><VSelect v-model="form.priority" label="Prioridade" clearable :items="Object.entries(PRIORITY_LABELS).map(([value, title]) => ({ value, title }))" />
            <VSelect v-model="form.category" label="Categoria" clearable :items="Object.entries(CATEGORY_LABELS).map(([value, title]) => ({ value, title }))" />
          </div>
          <VTextField v-model="form.company_id" label="ID da empresa (opcional)" clearable />
          <div class="row">
            <VTextField v-model.number="form.response_minutes" type="number" min="1" label="Primeira resposta (min)" />
            <VTextField v-model.number="form.resolution_minutes" type="number" min="1" label="Resolução (min)" />
          </div>
          <div class="row">
            <VTextField v-model.number="form.business_start_hour" type="number" min="0" max="23" label="Início do expediente" />
            <VTextField v-model.number="form.business_end_hour" type="number" min="1" max="24" label="Fim do expediente" />
          </div>
          <VTextField v-model="form.timezone" label="Fuso horário IANA" hint="Ex.: America/Campo_Grande" persistent-hint />
          <VTextarea v-model="holidayText" label="Feriados (AAAA-MM-DD)" hint="Uma data por linha; não conta no SLA" persistent-hint rows="3"/>
          <VSwitch v-model="form.is_active" label="Política ativa" color="primary" />
        </VCardText>
        <VCardActions>
          <VSpacer />
          <VBtn variant="text" @click="dialog = false">
            Cancelar
          </VBtn>
          <VBtn color="primary" variant="flat" :loading="saving" @click="save">
            Salvar política
          </VBtn>
        </VCardActions>
      </VCard>
    </VDialog>
  </div>
</template>

<style scoped>
.header-actions { display: flex; flex-wrap: wrap; gap: 10px; }
.policy-card { overflow: hidden; }
.policy-card strong { font-size: .75rem; }
.on, .off { padding: 4px 8px; border-radius: 99px; font-size: .58rem; font-weight: 700; }
.on { color: var(--color-success); background: var(--color-success-light); }
.off { color: var(--color-text-muted); background: var(--color-surface-soft); }
.dialog-card { padding: 10px; }
.form { display: grid; gap: 7px; }
.row { display: grid; grid-template-columns: 1fr 1fr; gap: 12px; }
@media (max-width: 600px) {
  .header-actions { width: 100%; }
  .header-actions :deep(.v-btn) { flex: 1 1 220px; }
  .row { grid-template-columns: 1fr; }
}
</style>
