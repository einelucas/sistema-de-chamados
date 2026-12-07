<script setup lang="ts">
// Página de detalhes de uma solicitação: dados, ações rápidas, comentários, histórico e anexos.
import type { RequestItem, RequestPriority, RequestStatus } from '~/types/request'
import { CATEGORY_LABELS } from '~/types/request'
import type { User } from '~/types/user'

definePageMeta({ middleware: 'auth' })

const route = useRoute()
const requestId = Number(route.params.id)

const { getRequest, deleteRequest, changeStatus, changePriority, changeAssignee, changeTeam, changeResolutionSla } = useRequests()
const { listUsers } = useUsers()
const { user, isAnalystOrAdmin, isAdmin } = useAuth()
const toast = useToast()

const request = ref<RequestItem | null>(null)
const loading = ref(true)
const busy=ref(false)
let generation=0,disposed=false
const assignableUsers = ref<User[]>([])
const teams=ref<import('~/composables/useServiceDesk').Team[]>([])
const deleteDialogOpen = ref(false)
const deleting = ref(false)

async function load(quiet=false) {
  const seq=++generation
  if(!quiet)loading.value=true
  try {
    const result=await getRequest(requestId)
    if(!disposed&&seq===generation)request.value=result
  } catch (error) {
    if(!disposed&&seq===generation){if([401,403,404].includes((error as any)?.statusCode))request.value=null;if(!quiet)toast.error(extractErrorMessage(error,'Não foi possível carregar a solicitação.'))}
  } finally {
    if(seq===generation)loading.value=false
  }
}

onMounted(async () => {
  await load()
  if (isAnalystOrAdmin.value) {
    try {
      const [response,teamList] = await Promise.all([listUsers(1, 200),useServiceDesk().listTeams()])
      assignableUsers.value = response.items.filter((u) => u.is_active&&['ADMIN','ANALYST'].includes(u.role))
      teams.value=teamList.filter(t=>t.is_active)
    } catch {
      // Silenciosamente ignora: o painel de ações apenas não terá a lista de responsáveis.
    }
  }
})

useSilentRefresh(async()=>{if(!busy.value&&!loading.value&&!deleting.value&&!deleteDialogOpen.value)await load(true)})
onBeforeUnmount(()=>{disposed=true;generation++})
const canEdit = computed(() => {
  if (!request.value || !user.value) return false
  if (isAdmin.value) return true
  return request.value.requester.id === user.value.id && request.value.status === 'ABERTA'
})

const canDelete = computed(() => {
  if (!request.value || !user.value) return false
  return !request.value.nexotiva && (isAdmin.value || request.value.requester.id === user.value.id)
})

async function handleStatusChange(status: RequestStatus,reason?:string,waitingForCustomer=false) {
  if (!request.value || busy.value) return
  busy.value=true;generation++
  try {
    request.value = await changeStatus(request.value.id, status, request.value.version,reason,waitingForCustomer)
    toast.success('Status atualizado.')
  } catch (error) {
    toast.error(extractErrorMessage(error))
    await load(true)
  } finally {busy.value=false}
}

async function handleTeamChange(teamId:number|null){if(!request.value||busy.value)return;busy.value=true;try{request.value=await changeTeam(request.value.id,teamId,request.value.version);toast.success('Equipe atualizada.')}catch(error){toast.error(extractErrorMessage(error));await load(true)}finally{busy.value=false}}

async function handlePriorityChange(priority: RequestPriority, reason?:string) {
  if (!request.value || busy.value) return
  busy.value=true;generation++
  try {
    request.value = await changePriority(request.value.id, priority, request.value.version, reason)
    toast.success('Criticidade atualizada.')
  } catch (error) {
    toast.error(extractErrorMessage(error))
    await load(true)
  } finally {busy.value=false}
}

async function handleResolutionSla(minutes:number,reason:string){
  if(!request.value||busy.value)return
  busy.value=true;generation++
  try{request.value=await changeResolutionSla(request.value.id,minutes,reason,request.value.version);toast.success("Prazo atualizado e comunicado ao cliente.")}
  catch(error){toast.error(extractErrorMessage(error));await load(true)}finally{busy.value=false}
}

async function handleAssigneeChange(assigneeId: number | null) {
  if (!request.value || busy.value) return
  busy.value=true;generation++
  try {
    request.value = await changeAssignee(request.value.id, assigneeId, request.value.version)
    toast.success('Responsável atualizado.')
  } catch (error) {
    toast.error(extractErrorMessage(error))
    await load(true)
  } finally {busy.value=false}
}

async function confirmDelete() {
  if (!request.value) return
  deleting.value = true
  try {
    await deleteRequest(request.value.id)
    toast.success('Solicitação removida.')
    await navigateTo('/solicitacoes')
  } catch (error) {
    toast.error(extractErrorMessage(error))
  } finally {
    deleting.value = false
    deleteDialogOpen.value = false
  }
}
</script>

<template>
  <div>
    <LayoutBreadcrumbs
      :items="[{ label: 'Dashboard', to: '/dashboard' }, { label: 'Solicitações', to: '/solicitacoes' }, { label: request ? `#${request.id}` : '...' }]"
    />

    <div v-if="loading" class="detail-loading">
      <UiSkeleton height="34px" width="44%" />
      <UiSkeleton height="24px" width="28%" />
      <div class="loading-grid">
        <UiSkeleton height="300px" />
        <UiSkeleton height="300px" />
      </div>
    </div>

    <template v-else-if="request">
      <div class="detail-header">
        <div class="detail-title">
          <p class="request-kicker"><UiIcon name="requests" :size="14" /> Solicitação #{{ request.id }}</p>
          <h1>{{ request.title }}</h1>
          <div class="badges-row">
            <UiStatusBadge :status="request.status" />
            <UiPriorityBadge :priority="request.priority" />
            <span class="category-tag">{{ CATEGORY_LABELS[request.category] }}</span>
          </div>
        </div>
        <div class="detail-actions">
          <VBtn v-if="canEdit" :to="`/solicitacoes/${request.id}/editar`" class="hub-action-button" color="secondary" variant="outlined">
            <UiIcon name="edit" :size="16" /> Editar
          </VBtn>
          <VBtn v-if="canDelete" class="hub-action-button" color="error" variant="flat" type="button" @click="deleteDialogOpen = true">
            <UiIcon name="trash" :size="16" /> Excluir
          </VBtn>
        </div>
      </div>

      <div class="detail-grid">
        <main class="detail-main">
          <section class="card info-card">
            <div class="section-heading">
              <span><UiIcon name="requests" :size="18" /></span>
              <div><h2>Visão geral</h2><p>Contexto e informações principais do atendimento.</p></div>
            </div>

            <VAlert v-if="request.operational_impact" type="warning" variant="tonal" class="mb-3"><strong>Impacto informado pelo cliente:</strong> {{ request.operational_impact }}</VAlert>
            <div v-if="request.service_code" class="mb-3"><strong>{{ request.service_code }} · {{ request.service_name }}</strong></div>
            <div class="description-block">
              <span class="meta-label">Descrição</span>
              <p class="description">{{ request.description }}</p>
            </div>

            <div class="meta-grid"><div v-if="request.nexotiva" class="meta-item"><div><span class="meta-label">Empresa / módulo</span><p>{{request.nexotiva.company_name}} · {{request.nexotiva.module_name}}</p><span>{{request.nexotiva.user_email}}</span></div></div><div v-if="request.application_name" class="meta-item"><div><span class="meta-label">Aplicação relacionada</span><p>{{request.application_name}}</p></div></div>
              <div class="meta-item">
                <span class="meta-icon"><UiIcon name="user" :size="17" /></span>
                <div><span class="meta-label">Solicitante</span><p>{{ request.nexotiva?.user_name || request.requester.name }}</p></div>
              </div>
              <div class="meta-item">
                <span class="meta-icon"><UiIcon name="users" :size="17" /></span>
                <div><span class="meta-label">Responsável</span><p>{{ request.assignee?.name || 'Não atribuído' }}</p></div>
              </div>
              <div class="meta-item">
                <span class="meta-icon"><UiIcon name="clock" :size="17" /></span>
                <div><span class="meta-label">Criada em</span><p>{{ formatDate(request.created_at) }}</p></div>
              </div>
              <div class="meta-item">
                <span class="meta-icon"><UiIcon name="activity" :size="17" /></span>
                <div>
                  <span class="meta-label">SLA de resolução</span>
                  <p :class="{ overdue: request.sla_state==='BREACHED' }">
                    {{ request.sla_resolution_due_at ? formatDate(request.sla_resolution_due_at) : 'Sem política aplicada' }}
                  </p>
                </div>
              </div>
              <div class="meta-item"><div><span class="meta-label">Prazo de primeira resposta</span><p>{{ request.sla_response_due_at ? formatDate(request.sla_response_due_at) : "Sem política aplicada" }}</p></div></div>
              <VAlert v-if="request.sla_paused" type="info" variant="tonal" density="compact">Resolução pausada por pendência do cliente. A primeira resposta continua contando.</VAlert>
              <div class="meta-item"><div><span class="meta-label">Primeira resposta registrada</span><p>{{ request.first_response_at ? formatDate(request.first_response_at) : "Pendente" }}</p></div></div>
              <div class="meta-item"><span class="meta-icon"><UiIcon name="team" :size="17" /></span><div><span class="meta-label">Equipe</span><p>{{request.team?.name||'Não definida'}}</p></div></div>
              <div class="meta-item"><span class="meta-icon"><UiIcon name="timer" :size="17" /></span><div><span class="meta-label">Situação do SLA</span><p><UiSlaBadge :state="request.sla_state"/></p></div></div>
              <div v-if="request.completed_at" class="meta-item">
                <span class="meta-icon"><UiIcon name="check" :size="17" /></span>
                <div><span class="meta-label">Concluída em</span><p>{{ formatDate(request.completed_at) }}</p></div>
              </div>
            </div>
          </section>

          <section class="card content-card">
            <SolicitacoesCommentsSection :request-id="request.id" :integrated="!!request.nexotiva" />
          </section>

          <section class="card content-card">
            <SolicitacoesAttachmentsSection :request-id="request.id" :integrated="!!request.nexotiva" />
          </section>
        </main>

        <aside class="detail-side">
          <SolicitacoesActionsPanel
            :request="request"
            :assignable-users="assignableUsers"
            :teams="teams"
            :busy="busy"
            @change-status="handleStatusChange"
            @change-status-with-reason="handleStatusChange"
            @change-priority="handlePriorityChange"
            @change-resolution-sla="handleResolutionSla"
            @change-assignee="handleAssigneeChange"
            @change-team="handleTeamChange"
          />
          <section class="card history-card">
            <SolicitacoesHistoryTimeline :request-id="request.id" />
          </section>
        </aside>
      </div>
    </template>

    <UiConfirmDialog
      v-model="deleteDialogOpen"
      title="Excluir solicitação"
      message="Tem certeza de que deseja excluir esta solicitação? Esta ação pode ser revertida apenas por um administrador."
      confirm-label="Excluir"
      danger
      :loading="deleting"
      @confirm="confirmDelete"
    />
  </div>
</template>

<style scoped>
.detail-loading { display: grid; gap: 12px; }
.loading-grid { display: grid; grid-template-columns: minmax(0, 1.65fr) minmax(280px, 0.72fr); gap: 20px; margin-top: 8px; }
.detail-header { display: flex; justify-content: space-between; align-items: flex-start; flex-wrap: wrap; gap: 18px; margin-bottom: 24px; }
.detail-title { position: relative; padding-left: 18px; }
.detail-title::before { content: ''; position: absolute; inset: 3px auto 2px 0; width: 3px; border-radius: 99px; background: linear-gradient(180deg, var(--color-primary), var(--color-accent)); box-shadow: 0 0 18px var(--color-primary-glow); }
.request-kicker { display: flex; align-items: center; gap: 6px; margin: 0 0 6px; color: var(--color-primary); font-size: 0.62rem; font-weight: 700; letter-spacing: 0.08em; text-transform: uppercase; }
.detail-title h1 { max-width: 820px; margin-bottom: 0; line-height: 1.25; }
.badges-row { display: flex; flex-wrap: wrap; gap: 8px; margin-top: 12px; }
.category-tag { display: inline-flex; align-items: center; min-height: 25px; padding: 4px 10px; color: var(--color-text-soft); background: var(--table-row-hover); border: 1px solid var(--color-border); border-radius: var(--radius-full); font-size: 0.62rem; font-weight: 700; }
.detail-actions { display: flex; flex-wrap: wrap; gap: 9px; }
.detail-grid { display: grid; grid-template-columns: minmax(0, 1.65fr) minmax(280px, 0.72fr); gap: 20px; align-items: start; }
.detail-main, .detail-side { display: flex; flex-direction: column; gap: 20px; min-width: 0; }
.detail-side { position: sticky; top: calc(var(--header-height) + 20px); }
.info-card, .content-card, .history-card { padding: clamp(18px, 2.6vw, 24px); overflow: hidden; }
.info-card::before { content: ''; position: absolute; inset: 0 auto 0 0; width: 3px; background: linear-gradient(180deg, var(--color-primary), transparent 70%); }
.section-heading { display: flex; align-items: center; gap: 11px; margin-bottom: 20px; padding-bottom: 16px; border-bottom: 1px solid var(--color-border); }
.section-heading > span { width: 38px; height: 38px; display: grid; place-items: center; flex-shrink: 0; color: var(--color-primary); background: var(--color-primary-light); border-radius: 10px; }
.section-heading h2 { margin: 0; font-size: 0.92rem; }
.section-heading p { margin: 3px 0 0; color: var(--color-text-muted); font-size: 0.63rem; }
.description-block { padding: 16px; background: var(--surface-translucent); border: 1px solid var(--color-border); border-radius: 13px; }
.description { margin: 7px 0 0; color: var(--color-text-soft); font-size: 0.78rem; line-height: 1.75; white-space: pre-wrap; }
.meta-grid { display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 10px; margin-top: 14px; }
.meta-item { display: flex; align-items: center; gap: 10px; min-width: 0; padding: 12px; background: var(--surface-translucent); border: 1px solid var(--color-border); border-radius: 12px; }
.meta-icon { width: 33px; height: 33px; display: grid; place-items: center; flex-shrink: 0; color: var(--color-primary); background: var(--color-primary-light); border-radius: 9px; }
.meta-label { color: var(--color-text-muted); font-size: 0.56rem; font-weight: 700; letter-spacing: 0.075em; text-transform: uppercase; }
.meta-item p { overflow: hidden; margin: 3px 0 0; color: var(--color-text-soft); font-size: 0.7rem; font-weight: 700; text-overflow: ellipsis; white-space: nowrap; }
.overdue { color: var(--color-danger) !important; }
@media (max-width: 1040px) {
  .detail-grid, .loading-grid { grid-template-columns: 1fr; }
  .detail-side { position: static; }
}
@media (max-width: 620px) {
  .detail-header, .detail-actions { width: 100%; }
  .detail-actions .btn { flex: 1; }
  .meta-grid { grid-template-columns: 1fr; }
}
</style>
