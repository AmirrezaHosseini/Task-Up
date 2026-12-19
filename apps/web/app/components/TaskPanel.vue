<script setup lang="ts">
import { tr, locale, statusTitle, activity } from '../lib/preferences'
import { X, Send, Archive, Link2, Check, Plus, FileText, Pencil, MessageSquare, RefreshCw } from 'lucide-vue-next'
import { account, board, activeTasks, api, base, project, closePanel, selected, draft as form, openTask, openDoc, task, priorities, kinds, date, editable, admin, toast, write, load, num } from '../lib/store'
type Entry={id:number,user_id:number,user__first_name:string,text:string,created:string,comment:boolean,edited:boolean}
const current=computed(()=>task(selected.value))
const editing=ref<number>(),note=ref(''),entries=ref<Entry[]>([]),busy=ref(false)
const readOnly=computed(()=>!editable.value||form.value.archived)
const changed=computed(()=>current.value&&current.value.version!==form.value.version)
const children=computed(()=>activeTasks.value.filter(t=>t.parent===selected.value))
const linked=computed(()=>board.value!.documents.filter(d=>!d.archived&&current.value?.documents.includes(d.id)))
const path=computed(()=> 'tasks/'+selected.value)
function copyLink(){navigator.clipboard.writeText(location.href).then(()=>toast(tr('Link copied')))}
async function history(){
  if(!selected.value)return
  try{entries.value=await api(base()+path.value+'/entries')}catch(e:any){toast(e.message,true)}
}
onMounted(history)
watch(()=>board.value?.revision,history)
async function save(archive=false){
  if(busy.value||!form.value.title?.trim())return
  busy.value=true
  try{
    const body={...form.value,due:form.value.due||null,points:typeof form.value.points==='number'?form.value.points:null,archived:archive}
    const result=await write(selected.value?path.value:'tasks',body,selected.value?'PATCH':'POST')
    if(!selected.value&&!archive)openTask(task(result.id))
    else closePanel()
    toast(archive?tr('Task archived'):tr('Task saved'))
  }catch(e:any){toast(e.message,true);await load(true)}
  finally{busy.value=false}
}
async function send(){
  if(!note.value.trim()||busy.value)return
  busy.value=true
  try{
    entries.value=await api(base()+path.value+'/entries',editing.value?'PATCH':'POST',{text:note.value,id:editing.value})
    note.value='';editing.value=undefined;await load(true)
  }catch(e:any){toast(e.message,true)}finally{busy.value=false}
}
async function link(id:number,remove=false){
  if(!id)return
  try{await write(path.value+'/documents/'+id,{},remove?'DELETE':'PUT')}
  catch(e:any){toast(e.message,true)}
}
</script>
<template>
  <section class="drawer" role="dialog" aria-modal="true" :aria-label="tr('Task details')">
    <div class="drawer-head"><button :aria-label="tr('Close')" @click="closePanel"><X/></button><span>{{project!.name}}</span><bdi v-if="current">{{project!.code}}-{{current.number}}</bdi><span v-else>{{tr('New task')}}</span><div class="grow"/>
      <button v-if="current" :title="tr('Copy link')" :aria-label="tr('Copy link')" @click="copyLink"><Link2/></button>
      <button v-if="current&&!readOnly&&(admin||account.user?.id===current.author)" :title="tr('Archive')" :aria-label="tr('Archive')" @click="save(true)"><Archive/></button>
    </div>
    <div class="drawer-body">
      <div v-if="changed" class="warning">{{tr('This task has changed.')}}<button @click="openTask(current)"><RefreshCw/>{{tr('Load latest version')}}</button></div>
      <form @submit.prevent="save()">
        <fieldset :disabled="readOnly">
          <input class="title-input" required v-model="form.title" :aria-label="tr('Task title')" :placeholder="tr('Task title')" maxlength="160" autofocus>
          <div class="fields">
            <label>{{tr('Status')}}<select v-model="form.stage"><option v-for="s in board!.stages" :value="s.id" :key="s.id">{{statusTitle(s.title)}}</option></select></label>
            <label>{{tr('Priority')}}<select v-model="form.priority"><option v-for="(v,k) in priorities" :key="k" :value="k">{{v}}</option></select></label>
          </div>
          <label>{{tr('Assignees')}}</label>
          <div class="flex flex-wrap gap-2"><label v-for="m in board!.members.filter(m=>m.role!=='viewer')" :key="m.id" class="chip" :class="{active:form.assignees?.includes(m.id)}">
            <input type="checkbox" v-model="form.assignees" :value="m.id"><span class="avatar" :class="'av'+(m.id%5)">{{m.name[0]}}</span>{{m.name}}
          </label></div>
          <label>{{tr('Description')}}<textarea v-model="form.description" :placeholder="tr('Details and acceptance criteria…')" rows="3"/></label>
          <div class="fields">
            <label>{{tr('Type')}}<select v-model="form.kind"><option v-for="(v,k) in kinds" :key="k" :value="k">{{v}}</option></select></label>
            <label>{{tr('Label')}}<input v-model="form.label" maxlength="50" :placeholder="tr('e.g. Design')"></label>
            <label>{{tr('Due date')}} {{date(form.due)}}<input type="date" v-model="form.due"></label>
            <label v-if="!form.parent">{{tr('Points')}}<input type="number" min="0" max="999" v-model.number="form.points" :placeholder="tr('Unestimated')"></label>
            <label v-if="!form.parent">{{tr('Sprint')}}<select v-model="form.sprint"><option :value="null">{{tr('No sprint')}}</option><option v-for="s in board!.sprints.filter(s=>s.state!=='closed')" :key="s.id" :value="s.id">{{s.name}}</option></select></label>
            <label>{{tr('Blocker')}}<input v-model="form.blocker" maxlength="250" :placeholder="tr('Reason for blocking')"></label>
          </div>
        </fieldset>
        <div class="flex justify-end mt-4"><button class="primary" :disabled="busy||!!changed" v-if="!readOnly"><Check/>{{selected?tr('Save changes'):tr('Create task')}}</button></div>
      </form>
      <template v-if="current">
        <hr>
        <button class="link" v-if="current.parent" @click="openTask(task(current.parent))">{{tr('Parent task')}} · {{task(current.parent)?.title}}</button>
        <template v-else>
          <h3>{{tr('Subtasks')}}</h3>
          <button v-for="c in children" :key="c.id" class="row" @click="openTask(c)">{{c.title}}</button>
          <button v-if="!readOnly" class="link" @click="openTask(undefined,{parent:current!.id})"><Plus/>{{tr('Add subtask')}}</button>
        </template>
        <hr>
        <h3>{{tr('Linked documents')}}</h3>
        <div class="flex items-center" v-for="d in linked" :key="d.id"><button @click="openDoc(d.id)"><FileText/>{{d.title}}</button><button v-if="!readOnly" :aria-label="tr('Unlink')" @click="link(d.id,true)"><X/></button></div>
        <select v-if="!readOnly" class="mt-2" :aria-label="tr('Link document')" @change="link(Number(($event.target as HTMLSelectElement).value));($event.target as HTMLSelectElement).value=''"><option value="">{{tr('Link a document…')}}</option><option v-for="d in board!.documents.filter(d=>!d.archived&&!current!.documents.includes(d.id))" :key="d.id" :value="d.id">{{d.title}}</option></select>
        <hr>
        <h3 class="flex gap-2 items-center"><MessageSquare/>{{tr('Comments and activity')}}</h3>
        <div v-for="n in entries" :key="n.id" class="entry" :class="{system:!n.comment}">
          <div class="flex gap-2 items-center"><strong>{{n.user__first_name}}</strong><small>{{date(n.created)}} · {{new Date(n.created).toLocaleTimeString(locale,{hour:'2-digit',minute:'2-digit'})}} {{n.edited?tr('· Edited'):''}}</small>
            <button v-if="n.comment&&!readOnly&&n.user_id===account.user!.id" :aria-label="tr('Edit comment')" @click="editing=n.id;note=n.text"><Pencil/></button></div>
          <p>{{n.comment?n.text:activity(n.text)}}</p>
        </div>
      </template>
    </div>
    <form class="composer" v-if="current&&!readOnly" @submit.prevent="send">
      <div v-if="note.endsWith('@')" class="flex flex-wrap"><button v-for="m in board!.members" type="button" :key="m.id" @click="note+=m.name+' '">{{m.name}}</button></div>
      <div class="flex gap-2 items-center"><textarea v-model="note" :placeholder="editing?tr('Edit comment'):tr('Write a comment or @mention someone…')" rows="2" maxlength="5000" @keydown.ctrl.enter="send"/>
      <button v-if="editing" type="button" @click="editing=undefined;note=''"><X/></button>
      <button :disabled="busy||!note.trim()" class="primary" :aria-label="tr('Send comment')"><Send/></button></div>
    </form>
  </section>
</template>
