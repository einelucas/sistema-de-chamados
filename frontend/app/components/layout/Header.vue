<script setup lang="ts">
const { user, logout } = useAuth()
const route = useRoute()
const toast = useToast()
const themeStore = useThemeStore()
const syncStatus=useState('central-sync-status',()=> 'idle')
const props = defineProps<{ menuOpen: boolean; menuControls: string }>()
const emit = defineEmits<{ 'toggle-menu': [] }>()
const userMenuOpen = ref(false)
const notificationsOpen=ref(false)
const notifications=ref<import('~/composables/useServiceDesk').CentralNotification[]>([])
const {listNotifications,readNotification,readAll}=useServiceDesk()
const unread=computed(()=>notifications.value.filter(item=>!item.read_at).length)
async function loadNotifications(){try{notifications.value=await listNotifications()}catch{}}
onMounted(()=>loadNotifications())
useSilentRefresh(loadNotifications)
async function openNotification(item:typeof notifications.value[number]){if(!item.read_at){await readNotification(item.id);item.read_at=new Date().toISOString()}notificationsOpen.value=false;if(item.request_id)await navigateTo(`/solicitacoes/${item.request_id}`)}
async function markAll(){await readAll();notifications.value.forEach(item=>item.read_at??=new Date().toISOString())}

const titles: { test: (path: string) => boolean; title: string; eyebrow: string }[] = [
  { test: (path) => path === '/dashboard', title: 'Dashboard', eyebrow: 'Visão geral' },
  { test: (path) => path === '/solicitacoes', title: 'Solicitações', eyebrow: 'Operação' },
  { test: (path) => path === '/solicitacoes/nova', title: 'Nova solicitação', eyebrow: 'Operação' },
  { test: (path) => path.includes('/editar'), title: 'Editar solicitação', eyebrow: 'Operação' },
  { test: (path) => /^\/solicitacoes\/\d+/.test(path), title: 'Detalhes da solicitação', eyebrow: 'Operação' },
  { test: (path) => path.startsWith('/admin/usuarios'), title: 'Gestão de usuários', eyebrow: 'Administração' },
  { test: (path) => path.startsWith('/admin/equipes'), title: 'Equipes de atendimento', eyebrow: 'Administração' },
  { test: (path) => path.startsWith('/admin/sla'), title: 'Políticas de SLA', eyebrow: 'Administração' },
  { test: (path) => path === '/perfil', title: 'Meu perfil', eyebrow: 'Conta' },
]

const pageInfo = computed(() => titles.find((item) => item.test(route.path)) || { title: 'Central', eyebrow: 'Nexotiva' })
const roleLabel = computed(() => ({ ADMIN: 'Administrador', ANALYST: 'Analista', USER: 'Usuário' })[user.value?.role || 'USER'])
const isDark = computed(() => themeStore.isDark)
const themeActionLabel = computed(() => isDark.value ? 'Ativar tema claro' : 'Ativar tema escuro')

async function toggleTheme() {
  try {
    await themeStore.toggle()
  } catch (error) {
    toast.error(extractErrorMessage(error, 'Não foi possível salvar a preferência de tema.'))
  }
}

watch(() => route.path, () => {
  userMenuOpen.value = false
  notificationsOpen.value=false
})
</script>

<template>
  <header class="header">
    <div class="header-inner">
      <div class="header-context">
        <button id="central-menu-toggle" type="button" class="sidebar-toggle" :aria-label="props.menuOpen ? 'Fechar menu lateral' : 'Abrir menu lateral'" :title="props.menuOpen ? 'Fechar menu lateral' : 'Abrir menu lateral'" :aria-expanded="props.menuOpen" :aria-controls="props.menuOpen ? props.menuControls : undefined" @click="emit('toggle-menu')">
          <UiIcon :name="props.menuOpen ? 'panelLeftClose' : 'panelLeftOpen'" :size="21" />
        </button>
        <div>
          <span class="eyebrow">{{ pageInfo.eyebrow }}</span>
          <strong>{{ pageInfo.title }}</strong>
        </div>
      </div>

      <div class="header-actions">
        <span class="environment-chip" role="status"><span /> {{syncStatus==='connected'?'Sincronizado':syncStatus==='offline'?'Sem conexão':'Atualização periódica'}}</span>

        <div class="notification-menu">
          <button class="icon-action" type="button" :aria-label="`Notificações${unread?`: ${unread} não lidas`:''}`" :aria-expanded="notificationsOpen" @click="notificationsOpen=!notificationsOpen;userMenuOpen=false">
            <UiIcon name="bell" :size="19"/><span v-if="unread" class="notification-count">{{unread>9?'9+':unread}}</span>
          </button>
          <div v-if="notificationsOpen" class="notification-dropdown">
            <div class="notification-heading"><div><strong>Notificações</strong><span>{{unread}} não lida(s)</span></div><button v-if="unread" @click="markAll">Marcar todas</button></div>
            <p v-if="!notifications.length" class="notification-empty">Nenhuma notificação por enquanto.</p>
            <button v-for="item in notifications" :key="item.id" class="notification-item" :class="{unread:!item.read_at}" @click="openNotification(item)"><span/><div><strong>{{item.title}}</strong><p>{{item.message}}</p><small>{{formatDate(item.created_at)}}</small></div></button>
          </div>
        </div>

        <button
          class="theme-toggle"
          type="button"
          :title="themeActionLabel"
          :aria-label="themeActionLabel"
          :disabled="themeStore.saving"
          @click="toggleTheme"
        >
          <span class="theme-icon">
            <UiIcon :name="isDark ? 'sun' : 'moon'" :size="18" />
          </span>
          <span class="theme-copy">
            <small>Tema</small>
            <strong>{{ isDark ? 'Escuro' : 'Claro' }}</strong>
          </span>
        </button>

        <div class="user-menu">
          <button class="user-trigger" :aria-expanded="userMenuOpen" @click="userMenuOpen = !userMenuOpen">
            <span class="avatar">{{ user?.name?.charAt(0)?.toUpperCase() ?? '?' }}</span>
            <span class="user-copy">
              <strong>{{ user?.name }}</strong>
              <small>{{ roleLabel }}</small>
            </span>
            <UiIcon name="chevronDown" :size="15" />
          </button>
          <div v-if="userMenuOpen" class="user-dropdown" @click="userMenuOpen = false">
            <div class="dropdown-heading">
              <span>Conta conectada</span>
              <strong>{{ user?.email }}</strong>
            </div>
            <NuxtLink to="/perfil" class="dropdown-item">
              <UiIcon name="user" :size="17" /> Meu perfil
            </NuxtLink>
            <button class="dropdown-item logout-item" @click="logout">
              <UiIcon name="logout" :size="17" /> Sair do sistema
            </button>
          </div>
        </div>
      </div>
    </div>
  </header>
</template>

<style scoped>
.header {
  position: sticky;
  top: 0;
  z-index: 50;
  height: var(--header-height);
  border-bottom: 1px solid var(--color-border);
  background: var(--header-glass);
  backdrop-filter: blur(18px);
}
.header-inner {
  height: 100%;
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 18px;
  padding: 0 30px;
}
.header-context {
  display: flex;
  align-items: center;
  gap: 13px;
  min-width: 0;
}
.header-context > div {
  display: flex;
  flex-direction: column;
  gap: 2px;
}
.eyebrow {
  color: var(--color-primary);
  font-size: 0.61rem;
  font-weight: 700;
  letter-spacing: 0.13em;
  text-transform: uppercase;
}
.header-context strong {
  color: var(--color-text-soft);
  font-size: 0.89rem;
}
.sidebar-toggle {
  display: grid;
  flex-shrink: 0;
  width: 42px;
  height: 42px;
  place-items: center;
  color: var(--color-text-soft);
  background: var(--color-surface);
  border: 1px solid var(--color-border);
  border-radius: var(--radius-md);
  cursor: pointer;
}
.sidebar-toggle:hover { background: var(--color-surface-soft); color: var(--color-primary); }
.sidebar-toggle:focus-visible { outline: 2px solid var(--color-primary); outline-offset: 2px; }
.header-actions {
  display: flex;
  align-items: center;
  gap: 12px;
}
.notification-menu{position:relative}.icon-action{position:relative;width:43px;height:43px;display:grid;place-items:center;color:var(--color-text-soft);background:var(--color-surface);border:1px solid var(--color-border);border-radius:12px;cursor:pointer}.icon-action:hover{color:var(--color-primary);border-color:var(--color-primary-border)}.notification-count{position:absolute;right:-4px;top:-5px;min-width:18px;height:18px;display:grid;place-items:center;padding:0 4px;color:#fff;background:var(--color-danger);border:2px solid var(--color-surface);border-radius:99px;font-size:.53rem;font-weight:800}.notification-dropdown{position:absolute;right:0;top:calc(100% + 10px);width:min(360px,calc(100vw - 24px));max-height:430px;overflow:auto;padding:8px;background:var(--color-surface);border:1px solid var(--color-border-strong);border-radius:15px;box-shadow:var(--shadow-lg)}.notification-heading{display:flex;justify-content:space-between;align-items:center;padding:9px 9px 12px;border-bottom:1px solid var(--color-border)}.notification-heading div{display:flex;flex-direction:column}.notification-heading strong{font-size:.8rem}.notification-heading span{color:var(--color-text-muted);font-size:.61rem}.notification-heading button{color:var(--color-primary);background:none;border:0;font-size:.62rem;font-weight:700;cursor:pointer}.notification-item{width:100%;display:flex;gap:9px;padding:11px 9px;color:inherit;background:transparent;border:0;border-bottom:1px solid var(--color-border);text-align:left;cursor:pointer}.notification-item:hover{background:var(--color-surface-soft)}.notification-item>span{width:7px;height:7px;margin-top:5px;flex:none;border-radius:50%;background:transparent}.notification-item.unread>span{background:var(--color-primary);box-shadow:0 0 8px var(--color-primary)}.notification-item div{min-width:0}.notification-item strong{font-size:.7rem}.notification-item p{margin:3px 0;color:var(--color-text-muted);font-size:.63rem;line-height:1.45}.notification-item small{color:var(--color-text-muted);font-size:.55rem}.notification-empty{padding:28px 12px;text-align:center;color:var(--color-text-muted);font-size:.68rem}
.environment-chip {
  display: inline-flex;
  align-items: center;
  gap: 7px;
  padding: 7px 11px;
  color: var(--color-text-muted);
  background: var(--surface-translucent);
  border: 1px solid var(--color-border);
  border-radius: var(--radius-full);
  font-size: 0.66rem;
  font-weight: 600;
}
.environment-chip span {
  width: 6px;
  height: 6px;
  border-radius: 50%;
  background: var(--color-primary);
  box-shadow: 0 0 8px var(--color-primary);
}
.theme-toggle {
  min-height: 45px;
  display: flex;
  align-items: center;
  gap: 9px;
  padding: 5px 11px 5px 6px;
  color: var(--color-text-soft);
  background: var(--color-surface);
  border: 1px solid var(--color-border);
  border-radius: 13px;
  cursor: pointer;
  transition: all var(--transition-fast);
}
.theme-toggle:hover:not(:disabled) {
  color: var(--color-primary);
  border-color: var(--color-primary-border);
  box-shadow: var(--shadow-sm);
  transform: translateY(-1px);
}
.theme-toggle:disabled {
  opacity: 0.6;
  cursor: wait;
}
.theme-icon {
  width: 33px;
  height: 33px;
  display: grid;
  place-items: center;
  flex-shrink: 0;
  color: var(--color-primary);
  background: var(--color-primary-light);
  border-radius: 9px;
}
.theme-copy {
  display: flex;
  flex-direction: column;
  align-items: flex-start;
  gap: 1px;
}
.theme-copy small {
  color: var(--color-text-muted);
  font-size: 0.56rem;
  letter-spacing: 0.06em;
  text-transform: uppercase;
}
.theme-copy strong {
  color: var(--color-text-soft);
  font-size: 0.68rem;
}
.user-menu { position: relative; }
.user-trigger {
  display: flex;
  align-items: center;
  gap: 10px;
  padding: 6px 8px 6px 6px;
  color: var(--color-text-soft);
  background: transparent;
  border: 1px solid transparent;
  border-radius: 13px;
  cursor: pointer;
  transition: all var(--transition-fast);
}
.user-trigger:hover,
.user-trigger[aria-expanded='true'] {
  background: var(--color-surface);
  border-color: var(--color-border);
}
.avatar {
  width: 38px;
  height: 38px;
  display: grid;
  place-items: center;
  flex-shrink: 0;
  color: var(--avatar-text);
  background: linear-gradient(145deg, var(--color-primary), var(--avatar-end));
  border-radius: 11px;
  font-size: 0.85rem;
  font-weight: 800;
  box-shadow: var(--avatar-shadow);
}
.user-copy {
  min-width: 0;
  display: flex;
  flex-direction: column;
  align-items: flex-start;
  gap: 2px;
}
.user-copy strong {
  max-width: 150px;
  overflow: hidden;
  color: var(--color-text);
  font-size: 0.75rem;
  text-overflow: ellipsis;
  white-space: nowrap;
}
.user-copy small {
  color: var(--color-text-muted);
  font-size: 0.62rem;
}
.user-dropdown {
  position: absolute;
  top: calc(100% + 10px);
  right: 0;
  width: 240px;
  overflow: hidden;
  padding: 7px;
  background: linear-gradient(180deg, var(--color-surface-soft), var(--color-surface));
  border: 1px solid var(--color-border-strong);
  border-radius: 15px;
  box-shadow: var(--shadow-lg);
}
.dropdown-heading {
  display: flex;
  flex-direction: column;
  gap: 4px;
  padding: 10px 11px 12px;
  margin-bottom: 5px;
  border-bottom: 1px solid var(--color-border);
}
.dropdown-heading span {
  color: var(--color-text-muted);
  font-size: 0.61rem;
  text-transform: uppercase;
  letter-spacing: 0.08em;
}
.dropdown-heading strong {
  overflow: hidden;
  color: var(--color-text-soft);
  font-size: 0.69rem;
  text-overflow: ellipsis;
  white-space: nowrap;
}
.dropdown-item {
  width: 100%;
  display: flex;
  align-items: center;
  gap: 9px;
  padding: 10px 11px;
  color: var(--color-text-soft);
  background: transparent;
  border: none;
  border-radius: 9px;
  text-align: left;
  text-decoration: none;
  font-size: 0.75rem;
  font-weight: 600;
  cursor: pointer;
}
.dropdown-item:hover {
  color: var(--color-primary);
  background: var(--color-primary-light);
}
.logout-item:hover {
  color: var(--color-danger);
  background: var(--color-danger-light);
}

@media (max-width: 1080px) {
  .environment-chip { display: none; }
}
@media (max-width: 900px) {
  .header-inner { padding: 0 18px; }
}
@media (max-width: 700px) {
  .theme-copy { display: none; }
  .theme-toggle { width: 43px; padding: 5px; justify-content: center; }
}
@media (max-width: 640px) {
  .user-copy,
  .user-trigger > svg { display: none; }
  .header-context strong { font-size: 0.8rem; }
  .header-inner { gap: 8px; padding-inline: 12px; }
  .header-context { gap: 8px; }
  .header-context > div { min-width: 0; }
  .header-context strong { overflow-wrap: anywhere; }
  .header-actions { gap: 6px; }
}
</style>
