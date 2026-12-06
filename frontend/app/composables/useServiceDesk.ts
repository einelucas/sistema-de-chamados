export interface Team { id:number;name:string;description:string|null;is_active:boolean;member_ids:number[] }
export interface SlaPolicy { id:number;name:string;service_code:string|null;priority:string|null;category:string|null;company_id:string|null;response_minutes:number;resolution_minutes:number;business_start_hour:number;business_end_hour:number;timezone:string;weekdays:string;holiday_dates:string[];is_active:boolean }
export interface CentralNotification { id:number;request_id:number|null;title:string;message:string;kind:string;read_at:string|null;created_at:string }

export function useServiceDesk(){
  const {$api}=useNuxtApp()
  return {
    listTeams:()=>$api<Team[]>('/teams'),
    createTeam:(body:Omit<Team,'id'>)=>$api<Team>('/teams',{method:'POST',body}),
    updateTeam:(id:number,body:Omit<Team,'id'>)=>$api<Team>(`/teams/${id}`,{method:'PUT',body}),
    listPolicies:()=>$api<SlaPolicy[]>('/sla-policies'),
    createPolicy:(body:Omit<SlaPolicy,'id'>)=>$api<SlaPolicy>('/sla-policies',{method:'POST',body}),
    updatePolicy:(id:number,body:Omit<SlaPolicy,'id'>)=>$api<SlaPolicy>(`/sla-policies/${id}`,{method:'PUT',body}),
    recalculatePolicies:()=>$api<{message:string;updated:number}>('/sla-policies/recalculate',{method:'POST'}),
    listNotifications:()=>$api<CentralNotification[]>('/notifications'),
    readNotification:(id:number)=>$api<CentralNotification>(`/notifications/${id}/read`,{method:'POST'}),
    readAll:()=>$api('/notifications/read-all',{method:'POST'}),
  }
}
