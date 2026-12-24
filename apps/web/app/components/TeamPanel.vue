<script setup lang="ts">
import { tr, statusTitle } from '../lib/preferences'
import { Copy, Plus, UserMinus, ArrowUp, ArrowDown } from 'lucide-vue-next'
import {account,api,board,project,roles,admin,write,panel,toast,refresh,switchProject,closePanel} from '../lib/store'
const data=reactive({workspace:project.value?.owner?project.value.workspace_id:0,workspace_name:'',name:'',code:''})
const spaces=computed(()=>account.value.projects.filter((p,i,all)=>p.owner&&all.findIndex(v=>v.workspace_id===p.workspace_id)===i))
const role=ref('member'),url=ref(''),stages=ref(board.value?.stages.map(s=>({...s,title:statusTitle(s.title)??s.title}))||[])
const choices=computed(()=>board.value?.role==='owner'?['admin','member','viewer']:['member','viewer'])
async function create(){
  try{
    const p=await api('projects','POST',data)
    await refresh()
    await switchProject(account.value.projects.find(v=>v.id===p.id)!)
    closePanel()
  }catch(e:any){toast(e.message,true)}
}
async function manage(action:string,id?:number,value?:string){
  try{
    if(action==='remove'&&!confirm(tr('Remove this member from the project?')))return
    const columns=stages.value.map(s=>{
      const source=board.value!.stages.find(row=>row.id===s.id)!
      return {...s,title:s.title===statusTitle(source.title)?source.title:s.title}
    })
    const result=await write('members',{action,id,role:value||'member',stages:columns})
    if(result.token)url.value=location.origin+location.pathname+'#invite='+result.token
    else toast(tr('Changes saved'))
  }catch(e:any){toast(e.message,true)}
}
async function copy(){await navigator.clipboard.writeText(url.value);toast(tr('Link copied'))}
function shift(i:number,by:number){stages.value.splice(i+by,0,...stages.value.splice(i,1))}
</script>
<template>
  <form v-if="panel==='project'" @submit.prevent="create">
    <h2>{{tr('Create a project')}}</h2>
    <label>{{tr('Workspace')}}<select v-model="data.workspace"><option :value="0">{{tr('New workspace')}}</option><option v-for="p in spaces" :key="p.id" :value="p.workspace_id">{{p.workspace}}</option></select></label>
    <label v-if="!data.workspace">{{tr('Workspace name')}}<input v-model="data.workspace_name" maxlength="80" required></label>
    <label>{{tr('Project name')}}<input v-model="data.name" maxlength="80" required></label>
    <label>{{tr('Project code')}}<input v-model="data.code" required pattern="[a-zA-Z][a-zA-Z0-9]{1,7}" dir="ltr" placeholder="SHOP"></label>
    <button class="primary mt-4"><Plus/>{{tr('Create project')}}</button>
  </form>
  <div v-else-if="board">
    <h2>{{tr('Project members')}}</h2>
    <div v-for="m in board.members" :key="m.id" class="row"><span class="avatar" :class="'av'+m.id%5">{{m.name[0]}}</span>{{m.name}}<div class="grow"/>
      <template v-if="admin&&choices.includes(m.role)">
        <select class="fit" :value="m.role" :aria-label="tr('Role for')+' '+m.name" @change="manage('role',m.id,($event.target as HTMLSelectElement).value)"><option v-for="r in choices" :key="r" :value="r">{{roles[r]}}</option></select>
        <button :aria-label="tr('Remove member')" @click="manage('remove',m.id)"><UserMinus/></button>
      </template>
      <span v-else class="muted">{{roles[m.role]}}</span>
    </div>
    <template v-if="admin">
      <h3 class="mt-5">{{tr('Single-use invite · valid for 48 hours')}}</h3>
      <div class="flex gap-2 my-3"><select class="fit" v-model="role" :aria-label="tr('Invite role')"><option v-for="r in choices" :key="r" :value="r">{{roles[r]}}</option></select><button class="primary" @click="manage('invite',undefined,role)">{{tr('Create invite link')}}</button></div>
      <div v-if="url" class="flex"><input dir="ltr" readonly :value="url"><button :aria-label="tr('Copy invite')" @click="copy"><Copy/></button></div>
      <hr>
      <h3>{{tr('Board columns')}}</h3>
      <div v-for="(s,i) in stages" :key="s.id" class="flex gap-1 my-2"><input v-model="s.title" maxlength="50"><button :aria-label="tr('Move up')" :disabled="i===0" @click="shift(i,-1)"><ArrowUp/></button><button :aria-label="tr('Move down')" :disabled="i===stages.length-1" @click="shift(i,1)"><ArrowDown/></button></div>
      <button class="outline" @click="manage('stages')">{{tr('Save columns')}}</button>
    </template>
  </div>
</template>
