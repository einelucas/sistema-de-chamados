<script setup lang="ts">
const props=defineProps<{state:string}>()
const meta=computed(()=>({NO_POLICY:['Sem SLA','neutral'],ON_TRACK:['No prazo','success'],AT_RISK:['Em risco','warning'],BREACHED:['SLA violado','danger'],MET:['SLA cumprido','success']}[props.state]??['Sem SLA','neutral']))
</script>
<template><span class="sla" :class="`sla--${meta[1]}`"><span/>{{meta[0]}}</span></template>
<style scoped>
.sla{display:inline-flex;align-items:center;gap:6px;min-height:25px;padding:4px 9px;border:1px solid var(--color-border);border-radius:999px;color:var(--color-text-muted);background:var(--color-surface-soft);font-size:.62rem;font-weight:700;white-space:nowrap}.sla span{width:6px;height:6px;border-radius:50%;background:currentColor}.sla--success{color:var(--color-success);background:var(--color-success-light)}.sla--warning{color:var(--color-warning);background:var(--color-warning-light)}.sla--danger{color:var(--color-danger);background:var(--color-danger-light)}
</style>
