// Tipos relacionados a solicitações, espelhando os schemas do backend.
import type { User } from './user'

export type RequestCategory = 'TI' | 'MANUTENCAO' | 'RH' | 'COMPRAS' | 'ADMINISTRATIVO' | 'OUTROS'
export type RequestPriority = 'NAO_CLASSIFICADA' | 'BAIXA' | 'MEDIA' | 'ALTA' | 'CRITICA'
export type RequestStatus = 'ABERTA' | 'EM_ANDAMENTO' | 'AGUARDANDO' | 'CONCLUIDA' | 'CANCELADA'

export interface RequestItem {
  id: number
  version: number
  nexotiva?: { company_id:string; company_name:string; user_name:string; user_email:string; module_slug:string; module_name:string } | null
  service_code?: string | null
  service_name?: string | null
  operational_impact?: string | null
  application_name?: string | null
  title: string
  description: string
  category: RequestCategory
  priority: RequestPriority
  status: RequestStatus
  requester: User
  assignee: User | null
  team: { id: number; name: string } | null
  due_date: string | null
  completed_at: string | null
  first_response_at: string | null
  first_resolved_at: string | null
  sla_response_due_at: string | null
  sla_resolution_due_at: string | null
  sla_state: 'NO_POLICY' | 'ON_TRACK' | 'AT_RISK' | 'BREACHED' | 'MET'
  sla_response_state?: RequestItem['sla_state']
  sla_resolution_state?: RequestItem['sla_state'] | 'PAUSED'
  sla_paused?: boolean
  sla_resolution_override_minutes?: number | null
  reopened_count: number
  waiting_reason: string | null
  cancellation_reason: string | null
  created_at: string
  updated_at: string
}

export type RequestListItem = Omit<RequestItem, 'description' | 'completed_at'>

export interface RequestCreatePayload {
  title: string
  description: string
  category: RequestCategory
  priority: RequestPriority
  due_date?: string | null
}

export interface RequestUpdatePayload {
  expected_version?: number
  title?: string
  description?: string
  category?: RequestCategory
  due_date?: string | null
}

export interface RequestFilters {
  service_code?: string
  company_id?: string
  module_slug?: string
  origin?: 'nexotiva' | 'internal' | ''
  queue?: 'unassigned' | 'overdue' | 'at_risk' | ''
  page?: number
  page_size?: number
  search?: string
  status?: RequestStatus | ''
  priority?: RequestPriority | ''
  category?: RequestCategory | ''
  requester_id?: number
  assignee_id?: number
  sort_by?: string
  sort_order?: 'asc' | 'desc'
}

export const CATEGORY_LABELS: Record<RequestCategory, string> = {
  TI: 'TI',
  MANUTENCAO: 'Manutenção',
  RH: 'RH',
  COMPRAS: 'Compras',
  ADMINISTRATIVO: 'Administrativo',
  OUTROS: 'Outros',
}

export const PRIORITY_LABELS: Record<RequestPriority, string> = {
  NAO_CLASSIFICADA: 'Não classificada',
  BAIXA: 'Baixa',
  MEDIA: 'Média',
  ALTA: 'Alta',
  CRITICA: 'Crítica',
}

export const STATUS_LABELS: Record<RequestStatus, string> = {
  ABERTA: 'Aberta',
  EM_ANDAMENTO: 'Em andamento',
  AGUARDANDO: 'Aguardando',
  CONCLUIDA: 'Concluída',
  CANCELADA: 'Cancelada',
}
