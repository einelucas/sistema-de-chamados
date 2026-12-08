<script setup lang="ts">
import { PRIORITY_LABELS, STATUS_LABELS } from '~/types/request'
import type { RequestItem, RequestPriority, RequestStatus } from '~/types/request'
import type { User } from '~/types/user'

const props = defineProps<{ request: RequestItem; assignableUsers: User[]; teams?:{id:number;name:string;member_ids:number[]}[]; busy?: boolean }>()
const emit = defineEmits<{
  'change-status': [status: RequestStatus]
  'change-priority': [priority: RequestPriority, reason?: string]
  'change-assignee': [assigneeId: number | null]
  'change-team': [teamId:number|null]
  'change-resolution-sla': [minutes:number, reason:string]
  'change-status-with-reason':[status:RequestStatus,reason:string,waitingForCustomer:boolean]
}>()

const { isAnalystOrAdmin } = useAuth()
const reason=ref(''), waitingForCustomer=ref(false)
const priorityReason=ref(''), pendingPriority=ref<RequestPriority|null>(null)
function cancelPriority(){pendingPriority.value=null;priorityReason.value=''}
watch(()=>props.request.priority,value=>{if(value===pendingPriority.value)cancelPriority()})
watch(()=>props.request.id,cancelPriority)
function selectPriority(value:RequestPriority){if(props.busy||!isAnalystOrAdmin.value)return;if(value===props.request.priority){cancelPriority();return}if(props.request.nexotiva){pendingPriority.value=value;priorityReason.value=''}else emit('change-priority',value)}
function confirmPriority(){if(props.busy||!pendingPriority.value||!priorityReason.value.trim())return;emit('change-priority',pendingPriority.value,priorityReason.value.trim())}
const transitions:Record<RequestStatus,RequestStatus[]>={ABERTA:['EM_ANDAMENTO','AGUARDANDO','CANCELADA'],EM_ANDAMENTO:['AGUARDANDO','CONCLUIDA','CANCELADA','ABERTA'],AGUARDANDO:['EM_ANDAMENTO','CANCELADA','ABERTA'],CONCLUIDA:['ABERTA'],CANCELADA:['ABERTA']}
const statusItems=computed(()=>[props.request.status,...transitions[props.request.status]].map(value=>({value,title:STATUS_LABELS[value]})))
const selectedStatus=ref<RequestStatus>(props.request.status)
watch(()=>props.request.status,value=>{selectedStatus.value=value;reason.value='';waitingForCustomer.value=false})
function requiresReason(value:RequestStatus){return ['AGUARDANDO','CANCELADA'].includes(value)||(!!props.request.nexotiva&&value==='CONCLUIDA')}
function status(value:RequestStatus){if(props.busy||!isAnalystOrAdmin.value)return;selectedStatus.value=value;if(requiresReason(value))return;emit('change-status',value)}
const awaitingAcceptance=computed(()=>!!props.request.nexotiva&&props.request.status==='ABERTA')
const needsLegacyAcceptance=computed(()=>!!props.request.nexotiva&&props.request.status==='EM_ANDAMENTO'&&!props.request.first_response_at)
function acceptTicket(){if(props.busy||!isAnalystOrAdmin.value)return;emit('change-status','EM_ANDAMENTO')}
function refuseTicket(){if(props.busy||!isAnalystOrAdmin.value)return;reason.value='';selectedStatus.value='CANCELADA'}
function cancelRefusal(){selectedStatus.value=props.request.status;reason.value=''}
const resolutionMinutes=ref<number|null>(null), resolutionReason=ref('')
const canAdjustResolution=computed(()=>isAnalystOrAdmin.value&&['NX.003','NX.004'].includes(props.request.service_code??'')&&!['CONCLUIDA','CANCELADA'].includes(props.request.status)&&!props.request.sla_paused)
function adjustResolution(){const minutes=Number(resolutionMinutes.value);if(Number.isInteger(minutes)&&minutes>0&&minutes<=525600&&resolutionReason.value.trim().length>=3)emit('change-resolution-sla',minutes,resolutionReason.value.trim())}
function confirmReason(){if(props.busy||!reason.value.trim())return;emit('change-status-with-reason',selectedStatus.value,reason.value.trim(),selectedStatus.value==='AGUARDANDO'&&waitingForCustomer.value)}
const filteredUsers=computed(()=>props.request.team?.id?props.assignableUsers.filter(u=>props.teams?.find(t=>t.id===props.request.team?.id)?.member_ids.includes(u.id)):props.assignableUsers)

</script>

<template>
  <div class="actions-panel card">
    <div class="panel-heading">
      <span><UiIcon name="activity" :size="18" /></span>
      <div><h3>Gerenciar solicitação</h3><p>Atualize o andamento e a responsabilidade.</p></div>
    </div>

    <div v-if="awaitingAcceptance" class="acceptance-box">
      <strong>Aguardando aceite</strong>
      <p>Ao aceitar, a primeira resposta será registrada e o cliente será informado. O prazo de resolução não será reiniciado.</p>
      <div v-if="isAnalystOrAdmin" class="d-flex flex-wrap ga-2">
        <VBtn type="button" color="primary" variant="flat" :loading="busy" :disabled="busy" @click="acceptTicket">Aceitar chamado</VBtn>
        <VBtn type="button" color="error" variant="outlined" :disabled="busy" @click="refuseTicket">Recusar chamado</VBtn>
      </div>
    </div>
    <div v-else-if="needsLegacyAcceptance&&isAnalystOrAdmin" class="acceptance-box">
      <p>Este chamado está em andamento, mas a primeira resposta ainda não foi registrada.</p>
      <VBtn type="button" color="primary" variant="flat" :loading="busy" :disabled="busy" @click="acceptTicket">Registrar aceite</VBtn>
    </div>
    <VSelect v-if="!awaitingAcceptance" label="Status" :items="statusItems" :model-value="selectedStatus" :disabled="!isAnalystOrAdmin||busy" class="mb-2" @update:model-value="status($event as RequestStatus)"/>
    <div v-if="selectedStatus!==request.status&&requiresReason(selectedStatus)" class="reason-box"><VTextarea v-model="reason" :label="selectedStatus==='AGUARDANDO'?'Motivo da espera':selectedStatus==='CONCLUIDA'?'Resolução (mensagem pública ao cliente)':awaitingAcceptance?'Justificativa da recusa *':'Motivo do cancelamento'" rows="2" :maxlength="selectedStatus==='AGUARDANDO'?200:500" hide-details/><VCheckbox v-if="selectedStatus==='AGUARDANDO'" v-model="waitingForCustomer" label="Pendência efetiva do cliente (pausar resolução)" hide-details/><div class="d-flex flex-wrap justify-end ga-2"><VBtn type="button" variant="text" :disabled="busy" @click="cancelRefusal">Voltar</VBtn><VBtn type="button" :color="awaitingAcceptance?'error':'primary'" variant="flat" size="small" :loading="busy" :disabled="busy||!reason.trim()" @click="confirmReason">{{awaitingAcceptance?'Confirmar recusa':'Confirmar alteração'}}</VBtn></div></div>

    <VSelect label="Criticidade" :items="Object.entries(PRIORITY_LABELS).filter(([value])=>value!=='NAO_CLASSIFICADA'||value===request.priority).map(([value,title])=>({value,title}))" :model-value="pendingPriority??request.priority" :disabled="!isAnalystOrAdmin||busy" :hint="request.nexotiva?'Selecione a criticidade e confirme com uma justificativa.':undefined" persistent-hint class="mb-4" @update:model-value="selectPriority($event as RequestPriority)"/>
    <div v-if="pendingPriority" class="reason-box"><strong>Classificar como {{PRIORITY_LABELS[pendingPriority]}}</strong><VTextarea v-model="priorityReason" label="Justificativa da criticidade *" maxlength="500" counter rows="2" :disabled="busy"/><div class="d-flex flex-wrap justify-end ga-2"><VBtn type="button" variant="text" :disabled="busy" @click="cancelPriority">Cancelar</VBtn><VBtn type="button" color="primary" variant="flat" :loading="busy" :disabled="busy||!priorityReason.trim()" @click="confirmPriority">Confirmar criticidade</VBtn></div></div>

    <div v-if="canAdjustResolution" class="reason-box"><strong>Ajustar prazo de resolução</strong><VTextField v-model.number="resolutionMinutes" type="number" min="1" max="525600" label="Novo total de minutos úteis desde a abertura"/><VTextarea v-model="resolutionReason" label="Justificativa pública ao cliente" rows="2" maxlength="350"/><VBtn :disabled="!resolutionMinutes||resolutionReason.trim().length<3" color="primary" variant="flat" @click="adjustResolution">Atualizar prazo</VBtn></div>
    <VAutocomplete v-if="teams?.length" label="Equipe" :items="[{title:'Sem equipe',value:0},...teams.map(t=>({title:t.name,value:t.id}))]" :model-value="request.team?.id??0" :disabled="!isAnalystOrAdmin" class="mb-4" @update:model-value="emit('change-team',$event||null)"/>
    <VAutocomplete label="Responsável" :items="[{title:'Não atribuído',value:0},...filteredUsers.map(u=>({title:u.name,value:u.id}))]" :model-value="request.assignee?.id??0" :disabled="!isAnalystOrAdmin" :menu-props="{contentClass:'hub-searchable-select-menu'}" class="mb-4" @update:model-value="emit('change-assignee',$event||null)"/>

    <p v-if="!isAnalystOrAdmin" class="hint">
      <UiIcon name="shield" :size="15" /> Apenas analistas e administradores podem alterar estes campos.
    </p>
  </div>
</template>

<style scoped>
.actions-panel { padding: 20px; overflow: hidden; }
.actions-panel::before {
  content: '';
  position: absolute;
  top: 0;
  left: 0;
  right: 0;
  height: 2px;
  background: linear-gradient(90deg, var(--color-primary), var(--color-accent));
}
.panel-heading {
  display: flex;
  align-items: center;
  gap: 10px;
  margin-bottom: 20px;
  padding-bottom: 15px;
  border-bottom: 1px solid var(--color-border);
}
.panel-heading > span {
  width: 36px;
  height: 36px;
  display: grid;
  place-items: center;
  color: var(--color-primary);
  background: var(--color-primary-light);
  border-radius: 10px;
}
.panel-heading h3 { margin: 0; font-size: 0.87rem; }
.panel-heading p { margin: 3px 0 0; color: var(--color-text-muted); font-size: 0.61rem; line-height: 1.4; }
.hint {
  display: flex;
  align-items: flex-start;
  gap: 7px;
  margin: 4px 0 0;
  padding: 10px;
  color: var(--color-text-muted);
  background: var(--surface-translucent);
  border: 1px solid var(--color-border);
  border-radius: 10px;
  font-size: 0.64rem;
  line-height: 1.45;
}
.reason-box{display:grid;gap:8px;margin:-2px 0 16px;padding:10px;background:var(--color-warning-light);border:1px solid color-mix(in srgb,var(--color-warning) 25%,transparent);border-radius:11px}.reason-box .v-btn{justify-self:end}
.acceptance-box{display:grid;gap:10px;padding:12px;margin-bottom:16px;border:1px solid var(--color-border);border-radius:10px}.acceptance-box p{font-size:.76rem;color:var(--color-text-muted);line-height:1.5;margin:0}
</style>
