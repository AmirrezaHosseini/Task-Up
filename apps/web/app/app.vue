<script setup lang="ts">
import { Send } from 'lucide-vue-next'
import { tr, language, dark, activity } from './lib/preferences'
import { Search, Plus, PanelRight, FolderKanban, Users, Inbox, FolderPlus, Columns3, List, LogOut, UserRoundCheck, ChevronLeft, FileText, ListTree, IterationCw, Archive, X, LayoutGrid, ArrowLeft, ChevronDown, Check, WifiOff } from 'lucide-vue-next'
import { account, board, project, ready, api, isOffline, admin, editable, panel, selected, filters, navigate, switchProject, openTask, openDoc, task, message, error, poll, view, toast, closePanel, refresh, guard, num, date } from './lib/store'
const tabs=computed(()=>[['board',tr('Board'),Columns3],['list',tr('List'),List],['backlog',tr('Backlog'),ListTree],['sprints',tr('Sprints'),IterationCw],['docs',tr('Docs'),FileText]] as const)
useHead(()=>({
  title:tr('Task Up')+' | '+tr('Workspace'),
  htmlAttrs:{lang:language.value,dir:language.value==='fa'?'rtl':'ltr','data-theme':dark.value?'dark':'light'}
}))
const side=ref(true), search=ref<HTMLInputElement>(), busy=ref(false)
const q=new URLSearchParams(location.search)
const invite=ref(new URLSearchParams(location.hash.slice(1)).get('invite'))
const login=reactive({email:'sara@example.test',password:'',name:''})
const register=ref(!!invite.value)
if(invite.value || q.has('telegram') || !['localhost','127.0.0.1'].includes(location.hostname))login.email=''
async function boot(){
  await refresh()
  if(account.value.user && !invite.value){
    const p=account.value.projects.find(p=>p.id===Number(q.get('p')))||account.value.projects[0]
    if(p){
      await switchProject(p)
      const t=task(Number(q.get('task')))
      if(t)openTask(t)
      else if(q.has('doc'))openDoc(Number(q.get('doc')))
    }else panel.value='project'
    if(q.has('telegram') && account.value.telegram)panel.value='telegram'
  }
}
async function enter(){
  busy.value=true
  try{
    await api('login','POST',{...login,name:register.value?login.name:'',token:invite.value})
    login.password='';invite.value=null
    history.replaceState(null,'',location.pathname)
    if(!q.has('p')){q.delete('task');q.delete('doc')}
    await boot()
  }catch(e:any){toast(e.message,true)}
  finally{busy.value=false}
}
async function exit(){
  if(!guard())return
  await api('logout','POST');location.replace(location.pathname)
}
async function read(id?:number){
  const n=account.value.notices.find(n=>n.id===id)
  await api('notices','POST',{ids:id?[id]:account.value.notices.map(n=>n.id)})
  if(n){
    await switchProject(account.value.projects.find(p=>p.id===n.entry__task__project_id)!)
    const t=task(n.entry__task_id)
    if(t)openTask(t)
  }
  await refresh()
}
function go(name:string){
  if(innerWidth<900)side.value=false
  navigate(name)
}
function pop(name:string){if(guard())panel.value=name}
function shortcut(e:KeyboardEvent){
  if(e.key==='Escape'&&panel.value)closePanel()
  if((e.ctrlKey||e.metaKey)&&e.key.toLowerCase()==='k'){e.preventDefault();search.value?.focus()}
}
let interval:number
onMounted(async()=>{
  side.value=innerWidth>=900
  try{await boot()}catch(e:any){toast(e.message,true);isOffline.value=true}finally{ready.value=true}
  interval=window.setInterval(()=>{if(!document.hidden&&account.value.user)poll()},10000)
  window.addEventListener('keydown',shortcut)
  window.addEventListener('focus',poll)
})
onUnmounted(()=>{clearInterval(interval);window.removeEventListener('keydown',shortcut);window.removeEventListener('focus',poll)})
</script>
<template>
  <div v-if="message" class="toast" :class="{bad:error}" role="alert">{{message}}</div>
  <div v-if="!ready" class="center h-screen">{{tr('Opening your workspace…')}}</div>
  <section v-else-if="!account.user||invite" class="login-page">
    <Preferences/>
    <form class="login-box" @submit.prevent="enter">
      <div class="brand"><img src="/favicon.svg" alt="" width="34">{{tr('Task Up')}}</div>
      <h1>{{invite?tr('Project invitation'):tr('Sign in to your workspace')}}</h1>
      <p class="muted">{{account.user?tr('Accept invitation as')+' '+account.user.name:tr('Sign in to access your team’s projects.')}}</p>
      <template v-if="!account.user">
        <label v-if="register">{{tr('Display name')}}<input v-model="login.name" required maxlength="50"></label>
        <label>{{register?tr('Email'):tr('Username or email')}}<input v-model="login.email" :type="register?'email':'text'" dir="ltr" autocomplete="username" autocapitalize="none" spellcheck="false" maxlength="150" required></label>
        <label>{{tr('Password')}}<input v-model="login.password" type="password" dir="ltr" required :autocomplete="register?'new-password':'current-password'" :minlength="register?10:1"></label>
      </template>
      <button class="primary" :disabled="busy">{{invite?tr('Accept invitation'):tr('Sign in')}}<ArrowLeft/></button>
      <button v-if="invite&&!account.user" type="button" class="link" @click="register=!register">{{register?tr('I have an account'):tr('Create account')}}</button>
    </form>
    <div class="login-art" aria-hidden="true"><div class="demo-tile" v-for="(s,i) in [tr('Design the address form'),tr('Review the checkout flow'),tr('Ship a new release')]" :key="s">
      <span class="dot" :class="'color'+i"/><strong>{{s}}</strong><span class="avatar" :class="'av'+i">{{[tr('S'),tr('R'),tr('L')][i]}}</span>
    </div></div>
  </section>
  <div v-else class="shell">
    <header class="top">
      <div class="flex items-center gap-3"><button :aria-label="tr('Toggle sidebar')" @click="side=!side"><PanelRight/></button><div class="brand"><img src="/favicon.svg" width="25" alt="">{{tr('Task Up')}}</div></div>
      <label class="search"><Search/><input ref="search" v-model="filters.q" type="search" :placeholder="tr('Search project tasks')" @input="!['list','board','mine'].includes(view) && go('board')"><kbd>Ctrl K</kbd></label>
      <div class="flex items-center gap-3"><WifiOff v-if="isOffline" :aria-label="tr('Offline')"/><span class="today">{{date(new Date().toISOString(),true)}}</span><Preferences/><button :aria-label="tr('Sign out')" :title="tr('Sign out')" @click="exit"><LogOut/></button></div>
    </header>
    <div class="surface">
      <div v-if="side" class="shade mobile-only" @click="side=false"/>
      <aside v-if="side" class="sidebar">
        <div class="workspace"><span class="workspace-logo">{{project?.workspace[0]||tr('T')}}</span><b>{{project?.workspace||tr('Workspace')}}</b></div>
        <button :class="{active:view==='mine'}" @click="go('mine')"><UserRoundCheck/>{{tr('My tasks')}}</button>
        <button @click="pop('inbox')"><Inbox/>{{tr('Inbox')}} <span class="badge" v-if="account.notices.length">{{num(account.notices.length)}}</span></button>
        <button :class="{active:view==='docs'}" @click="go('docs')"><FileText/>{{tr('Documents')}}</button>
        <div class="section-label">{{tr('Projects')}}<button :title="tr('Create project')" :aria-label="tr('Create project')" @click="pop('project')"><Plus/></button></div>
        <button v-for="p in account.projects" :key="p.id" :class="{active:p.id===project?.id&&!['mine','docs','archive'].includes(view)}" @click="switchProject(p);go('board')"><FolderKanban/>{{p.name}}<small v-if="p.workspace_id!==project?.workspace_id">{{p.workspace}}</small></button>
        <button class="muted" @click="pop('project')"><FolderPlus/>{{tr('New project')}}</button>
        <div class="grow"/>
        <button v-if="account.telegram" @click="pop('telegram')"><Send/>Telegram</button>
        <button v-if="board" @click="pop('members')"><Users/>{{tr('Project members')}}</button>
        <button v-if="board" :class="{active:view==='archive'}" @click="go('archive')"><Archive/>{{tr('Archive')}}</button>
        <div class="profile"><span class="avatar av1">{{account.user.name[0]}}</span><div>{{account.user.name}}<small dir="ltr">{{account.user.email}}</small></div></div>
      </aside>
      <main v-if="board&&project">
        <div class="project-head">
          <div class="flex items-center gap-2"><LayoutGrid class="muted"/><span class="crumb">{{project.workspace}}</span><ChevronLeft class="muted"/><h1>{{project.name}}</h1></div>
          <div class="flex items-center gap-3">
            <button class="people" @click="pop('members')" :aria-label="tr('Manage members')"><span v-for="m in board.members.slice(0,5)" :key="m.id" :class="'avatar av'+(m.id%5)" :title="m.name">{{m.name[0]}}</span><span class="avatar add"><Plus/></span></button>
            <button class="primary" v-if="editable" @click="openTask()"><Plus/>{{tr('New task')}}</button>
          </div>
        </div>
        <nav class="tabs">
          <button v-for="[key,name,icon] in tabs" :key="key" :class="{active:view===key}" @click="go(key)"><component :is="icon"/>{{name}}</button>
        </nav>
        <WorkBoard v-if="['board','list','mine','archive'].includes(view)"/>
        <SprintBoard v-else-if="view==='sprints'||view==='backlog'"/>
        <DocSpace v-else-if="view==='docs'"/>
      </main>
      <div v-else class="center grow"><button class="primary" @click="pop('project')">{{tr('Create your first project')}}</button></div>
    </div>
    <div v-if="panel" class="shade" @mousedown.self="closePanel">
      <TaskPanel v-if="panel==='task'" :key="selected??0"/>
      <section v-else class="modal" role="dialog" aria-modal="true">
        <button class="close" :aria-label="tr('Close')" @click="closePanel"><X/></button>
        <template v-if="panel==='inbox'">
          <h2>{{tr('Inbox')}}</h2>
          <div v-if="!account.notices.length" class="empty">{{tr('No new notifications.')}}</div>
          <button v-else class="link" @click="read()"><Check/>{{tr('Mark all as read')}}</button>
          <button v-for="n in account.notices" :key="n.id" class="row" @click="read(n.id)"><b>{{n.entry__task__title}}</b> {{n.entry__user__first_name}} · {{n.entry__comment?n.entry__text:activity(n.entry__text)}}</button>
        </template>
        <TelegramPanel v-else-if="panel==='telegram'"/>
        <TeamPanel v-else/>
      </section>
    </div>
  </div>
</template>
