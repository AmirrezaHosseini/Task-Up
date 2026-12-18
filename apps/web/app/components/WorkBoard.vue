<script setup lang="ts">
import { SlidersHorizontal, CalendarDays, Flag, Plus, MessageSquare, Ban, CircleCheck, CircleDashed, CircleDot, Bug, CheckSquare, BookOpen, Hash, ChevronDown, X, GitFork, ArchiveRestore, Layers3, Tag } from 'lucide-vue-next'
import {num, date, today, board, activeTasks, project, person, stage, admin, editable, priorities, filters, filtered, shown, reset, view, openTask, openDoc, move, toast, write, type Task} from '../lib/store'
const filterOpen=ref(false)
const drag=ref<Task>(),over=ref(0),before=ref(0)
const list=computed(()=>view.value==='archive'?board.value!.tasks.filter(t=>t.archived):shown.value)
const cols=computed(()=>board.value!.stages.map(s=>({...s,rows:list.value.filter(t=>t.stage===s.id)})))
const labelColor=(label:string)=>['mint','purple','sky','orange','pink'][Array.from(label).reduce((a,c)=>a+c.charCodeAt(0),0)%5]
function stop(){drag.value=undefined;over.value=before.value=0}
function drop(col:number,id?:number){
  if(drag.value)move(drag.value,col,id)
  stop()
}
function dragOver(e:DragEvent,id:number){
  if(!drag.value)return
  over.value=id
  const el=(e.target as HTMLElement).closest<HTMLElement>('[data-ticket]')
  before.value=filtered.value?0:Number(el?.dataset.ticket||0)
}
async function recover(id:number,version:number,doc=false){
  try{await write((doc?'documents/':'tasks/')+id,{archived:false,version},'PATCH');toast('بازیابی شد')}
  catch(e:any){toast(e.message,true)}
}
</script>
<template>
  <div class="toolbar" v-if="view!=='archive'">
    <strong v-if="view==='mine'">کارهای من در این پروژه</strong>
    <div v-else class="inline-field"><Layers3/><select v-model="filters.sprint" aria-label="انتخاب اسپرینت"><option :value="0">کل پروژه</option><option v-for="s in board!.sprints.filter(s=>s.state!=='closed')" :key="s.id" :value="s.id">{{s.name}}</option></select><ChevronDown/></div>
    <div class="divider"/>
    <span class="muted text-xs">{{num(shown.length)}} تسک</span>
    <div class="grow"/>
    <button v-if="filtered" class="link" @click="reset"><X/>پاک کردن</button>
    <button class="outline" :class="{active:filterOpen||filtered}" @click="filterOpen=!filterOpen"><SlidersHorizontal/>فیلتر</button>
  </div>
  <div v-if="filterOpen&&view!=='archive'" class="filters">
    <select aria-label="مسئول" v-model="filters.owner"><option :value="0">همهٔ مسئولان</option><option :value="-1">بدون مسئول</option><option v-for="m in board!.members" :key="m.id" :value="m.id">{{m.name}}</option></select>
    <select aria-label="وضعیت" v-model="filters.stage"><option :value="0">همهٔ وضعیت‌ها</option><option v-for="s in board!.stages" :key="s.id" :value="s.id">{{s.title}}</option></select>
    <select aria-label="اولویت" v-model="filters.priority"><option value="">همهٔ اولویت‌ها</option><option v-for="(v,k) in priorities" :key="k" :value="k">{{v}}</option></select>
    <select aria-label="موعد" v-model="filters.due"><option value="">همهٔ موعدها</option><option value="today">امروز</option><option value="late">عقب‌افتاده</option></select>
  </div>
  <div class="kanban" v-if="view==='board'">
    <section v-for="(s,i) in cols" v-show="!filters.stage||s.id===filters.stage" :key="s.id" class="lane" :class="['color'+(s.done?3:i%3),{dragover:over===s.id}]" @dragover.prevent="dragOver($event,s.id)" @drop.prevent="drop(s.id,before||undefined)">
      <div class="lane-head"><span class="stage-pill"><component :is="s.done?CircleCheck:i===0?CircleDashed:CircleDot"/>{{s.title}}</span><small>{{num(s.rows.length)}}</small><div class="grow"/><button v-if="editable" :aria-label="'ایجاد در '+s.title" @click="openTask(undefined,{stage:s.id})"><Plus/></button></div>
      <button v-for="t in s.rows" :key="t.id" :data-ticket="t.id" class="ticket" :class="{moving:drag?.id===t.id,insert:before===t.id&&drag?.id!==t.id}" :draggable="editable" @dragstart="drag=t;$event.dataTransfer?.setData('text/plain',String(t.id))" @dragend="stop" @click="openTask(t)">
        <span class="ticket-top"><span class="ticket-code"><component :is="t.kind==='bug'?Bug:t.kind==='story'?BookOpen:CheckSquare" :class="t.kind"/><bdi>{{project!.code}}-{{t.number}}</bdi></span><Flag :class="'flag '+t.priority" :aria-label="priorities[t.priority]" :title="priorities[t.priority]"/></span>
        <span class="ticket-title"><GitFork v-if="t.parent"/>{{t.title}}</span>
        <span v-if="t.blocker" class="danger flex items-center gap-1"><Ban/>{{t.blocker}}</span>
        <span v-if="t.label" class="tag" :class="labelColor(t.label)">{{t.label}}</span>
        <span class="ticket-bottom">
          <span class="people"><span v-for="a in t.assignees" :class="'avatar av'+(a%5)" :title="person(a)?.name" :key="a">{{person(a)?.name[0]}}</span><span v-if="!t.assignees.length" class="text-xs">بدون مسئول</span></span>
          <span v-if="t.due" class="meta" :class="{danger:t.due<today()&&!s.done}"><CalendarDays/>{{date(t.due)}}</span>
          <span class="grow"/><span class="meta" v-if="t.comments"><MessageSquare/>{{num(t.comments)}}</span>
          <span class="points" v-if="t.points!==null" title="امتیاز">{{num(t.points)}}</span>
        </span>
      </button>
      <button v-if="editable" class="quick" @click="openTask(undefined,{stage:s.id})"><Plus/>افزودن تسک</button>
    </section>
  </div>
  <section class="page" v-else>
    <h2 v-if="view==='archive'">بایگانی</h2>
    <div class="row" v-for="t in list" :key="t.id">
      <button class="grow justify-start" @click="openTask(t)"><bdi class="muted">{{project!.code}}-{{t.number}}</bdi><strong>{{t.title}}</strong></button>
      <span>{{t.assignees.map(m=>person(m)?.name).join('، ')}}</span><span class="muted">{{date(t.due)}}</span>
      <select class="fit" :value="t.stage" :disabled="!editable||t.archived" aria-label="تغییر وضعیت" @change="move(t,Number(($event.target as HTMLSelectElement).value))"><option v-for="s in board!.stages" :key="s.id" :value="s.id">{{s.title}}</option></select>
      <button v-if="admin&&t.archived" @click="recover(t.id,t.version)"><ArchiveRestore/>بازیابی</button>
    </div>
    <div v-if="!list.length" class="empty">تسکی در این نما وجود ندارد.</div>
    <template v-if="view==='archive'"><div class="row" v-for="d in board!.documents.filter(d=>d.archived)" :key="d.id">{{d.title}}<button v-if="admin" @click="recover(d.id,d.version,true)">بازیابی سند</button></div></template>
  </section>
</template>
