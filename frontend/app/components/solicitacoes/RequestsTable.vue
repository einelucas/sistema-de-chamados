<script setup lang="ts">
import type { RequestListItem } from '~/types/request'
import { CATEGORY_LABELS } from '~/types/request'

defineProps<{ items: RequestListItem[] }>()
</script>

<template>
  <div class="table-wrapper">
    <table>
      <thead>
        <tr>
          <th>Solicitação</th>
          <th>Empresa / Módulo</th>
          <th>Categoria</th>
          <th>Prioridade</th>
          <th>Status</th>
          <th>SLA</th>
          <th>Solicitante</th>
          <th>Responsável</th>
          <th>Prazo</th>
          <th>Criada em</th>
        </tr>
      </thead>
      <tbody>
        <tr v-for="item in items" :key="item.id" class="row-link" @click="navigateTo(`/solicitacoes/${item.id}`)">
          <td class="title-cell">
            <span>#{{ item.id }}<template v-if="item.service_code"> · {{ item.service_code }} {{ item.service_name }}</template></span>
            <strong>{{ item.title }}</strong>
          </td>
          <td><template v-if="item.nexotiva"><strong>{{item.nexotiva.company_name}}</strong><div>{{item.nexotiva.module_name}}</div><div v-if="item.application_name" class="application-label">{{item.application_name}}</div></template><span v-else>Interno</span></td>
          <td><span class="category-pill">{{ CATEGORY_LABELS[item.category] }}</span></td>
          <td><UiPriorityBadge :priority="item.priority" /></td>
          <td><UiStatusBadge :status="item.status" /></td>
          <td><UiSlaBadge :state="item.sla_state" /></td>
          <td>{{ item.nexotiva?.user_name || item.requester.name }}</td>
          <td>{{ item.assignee?.name || '—' }}</td>
          <td :class="{ overdue: item.sla_state==='BREACHED'||isOverdue(item.due_date, item.status) }">
            {{ item.sla_resolution_due_at ? formatDateOnly(item.sla_resolution_due_at) : item.due_date ? formatDateOnly(item.due_date) : '—' }}
          </td>
          <td>{{ formatDateOnly(item.created_at) }}</td>
        </tr>
      </tbody>
    </table>
  </div>
</template>

<style scoped>
.row-link { cursor: pointer; }
.title-cell { min-width: 245px; max-width: 330px; }
.title-cell span {
  display: block;
  margin-bottom: 4px;
  color: var(--color-primary);
  font-size: 0.59rem;
  font-weight: 700;
}
.title-cell strong {
  display: block;
  overflow: hidden;
  color: var(--color-text-soft);
  font-size: 0.77rem;
  text-overflow: ellipsis;
  white-space: nowrap;
}
.category-pill {
  display: inline-flex;
  padding: 5px 9px;
  color: var(--color-text-muted);
  background: var(--table-row-hover);
  border: 1px solid var(--color-border);
  border-radius: var(--radius-full);
  font-size: 0.65rem;
  font-weight: 600;
}
.application-label{color:var(--color-text-muted);font-size:.72rem;margin-top:3px}
.overdue { color: var(--color-danger); font-weight: 700; }
</style>
