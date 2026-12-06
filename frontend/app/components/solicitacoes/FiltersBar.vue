<script setup lang="ts">
import { CATEGORY_LABELS, PRIORITY_LABELS, STATUS_LABELS } from '~/types/request'
import type { RequestFilters } from '~/types/request'

const props = defineProps<{ modelValue: RequestFilters }>()
const emit = defineEmits<{ 'update:modelValue': [value: RequestFilters]; change: [] }>()

function update<K extends keyof RequestFilters>(key: K, value: RequestFilters[K]) {
  emit('update:modelValue', { ...props.modelValue, [key]: value, page: 1 })
  emit('change')
}

const {isAnalystOrAdmin}=useAuth()
const {$api}=useNuxtApp()
type Context={company_id:string;company_name:string;module_slug:string;module_name:string}
const contexts=ref<Context[]>([])
const companies=computed(()=>Array.from(new Map(contexts.value.map(c=>[c.company_id,c.company_name])).entries()))
const modules=computed(()=>Array.from(new Map(contexts.value.filter(c=>!props.modelValue.company_id||c.company_id===props.modelValue.company_id).map(c=>[c.module_slug,c.module_name])).entries()))
onMounted(async()=>{if(isAnalystOrAdmin.value){try{contexts.value=await $api<Context[]>('/requests/contexts')}catch{}}})
function company(value:string){emit('update:modelValue',{...props.modelValue,company_id:value,module_slug:'',origin:value?'nexotiva':'',page:1});emit('change')}
let searchTimeout: ReturnType<typeof setTimeout>
function onSearchInput(value: string | null) {
  clearTimeout(searchTimeout)
  searchTimeout = setTimeout(() => update('search', value ?? ''), 350)
}
onBeforeUnmount(()=>clearTimeout(searchTimeout))
function sort(value:string){const [sort_by,order]=value.split(':');emit('update:modelValue',{...props.modelValue,sort_by,sort_order:order==='asc'?'asc':'desc',page:1});emit('change')}
</script>

<template>
<div class="filters-bar card">
<VTextField label="Pesquisar" placeholder="Título ou descrição" :model-value="modelValue.search||''" hide-details clearable class="filter-search" @update:model-value="onSearchInput"><template #prepend-inner><UiIcon name="search" :size="18"/></template></VTextField>
<VAutocomplete v-if="isAnalystOrAdmin" label="Empresa" :items="[{title:'Todas',value:''},...companies.map(([value,title])=>({value,title}))]" :model-value="modelValue.company_id||''" :menu-props="{contentClass:'hub-searchable-select-menu'}" hide-details @update:model-value="company($event??'')"/>
<VAutocomplete v-if="isAnalystOrAdmin" label="Módulo" :items="[{title:'Todos',value:''},...modules.map(([value,title])=>({value,title}))]" :model-value="modelValue.module_slug||''" :menu-props="{contentClass:'hub-searchable-select-menu'}" hide-details @update:model-value="update('module_slug',$event??'')"/>
<VSelect v-if="isAnalystOrAdmin" label="Serviço" :items="[{title:'Todos',value:''},{title:'NX.001 · Solicitar acesso',value:'NX.001'},{title:'NX.002 · Reportar um problema',value:'NX.002'},{title:'NX.003 · Solicitar novo módulo',value:'NX.003'},{title:'NX.004 · Solicitar melhoria',value:'NX.004'},{title:'NX.005 · Tirar uma dúvida',value:'NX.005'}]" :model-value="modelValue.service_code||''" hide-details @update:model-value="update('service_code',$event??'')"/>
<VSelect v-if="isAnalystOrAdmin" label="Fila" :items="[{title:'Todos os chamados',value:''},{title:'Sem responsável',value:'unassigned'},{title:'SLA em risco',value:'at_risk'},{title:'SLA violado',value:'overdue'}]" :model-value="modelValue.queue||''" hide-details @update:model-value="update('queue',$event as RequestFilters['queue'])"/>
<VSelect label="Status" :items="[{title:'Todos',value:''},...Object.entries(STATUS_LABELS).map(([value,title])=>({value,title}))]" :model-value="modelValue.status||''" hide-details @update:model-value="update('status',$event as RequestFilters['status'])"/>
<VSelect label="Prioridade" :items="[{title:'Todas',value:''},...Object.entries(PRIORITY_LABELS).map(([value,title])=>({value,title}))]" :model-value="modelValue.priority||''" hide-details @update:model-value="update('priority',$event as RequestFilters['priority'])"/>
<VSelect label="Categoria" :items="[{title:'Todas',value:''},...Object.entries(CATEGORY_LABELS).map(([value,title])=>({value,title}))]" :model-value="modelValue.category||''" hide-details @update:model-value="update('category',$event as RequestFilters['category'])"/>
<VSelect label="Ordenação" :items="[{title:'Mais recentes',value:'created_at:desc'},{title:'Mais antigas',value:'created_at:asc'},{title:'Maior prioridade',value:'priority:desc'},{title:'Status',value:'status:asc'},{title:'Prazo',value:'due_date:asc'}]" :model-value="`${modelValue.sort_by}:${modelValue.sort_order}`" hide-details @update:model-value="sort($event)"/>
</div></template><style scoped>.filters-bar{display:grid;grid-template-columns:repeat(auto-fit,minmax(150px,1fr));align-items:center;gap:12px;padding:16px;margin-bottom:16px}.filter-search{grid-column:span 2}@media(max-width:620px){.filters-bar{grid-template-columns:1fr}.filter-search{grid-column:auto}}</style>
