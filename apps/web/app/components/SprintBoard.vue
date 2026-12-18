<script setup lang="ts">
import { Plus, ArrowUp, ArrowDown, Play, CircleCheck } from 'lucide-vue-next'
import { board, activeTasks, project, date, editable, admin, openTask, view, stage, write, toast, load, num, move, type Sprint, type Task, type Report } from '../lib/store'
const creating=ref(false),draft=reactive({name:'',goal:'',start:'',end:''})
const planned=computed(()=>board.value!.sprints.filter(s=>s.state==='planned'))
const backlog=computed(()=>activeTasks.value.filter(t=>!t.parent&&!t.sprint&&!stage(t.stage)?.done).sort((a,b)=>a.backlog_rank-b.backlog_rank))
const closing=ref<number>(),revision=ref(0),dest=ref<number|null>(null)
function items(s:Sprint){return activeTasks.value.filter(t=>t.sprint===s.id&&!t.parent)}
function rows(s:Sprint):Report[]{return s.state==='closed'?s.report:items(s).map(t=>({...t,stage__done:stage(t.stage)!.done,stage__title:stage(t.stage)!.title}))}
function sum(r:Report[]){return num(r.reduce((a,t)=>a+(t.points||0),0))}
async function act(action:string,id?:number){
  try{await write('sprints',{...draft,id,action,revision:revision.value,destination:dest.value})
    creating.value=false;closing.value=undefined;dest.value=null;Object.assign(draft,{name:'',goal:'',start:'',end:''});toast('اسپرینت به‌روزرسانی شد')}
  catch(e:any){toast(e.message,true);closing.value=undefined;await load(true)}
}
async function plan(t:Task,sprint:number|null){
  try{await write('tasks/'+t.id,{version:t.version,sprint},'PATCH')}catch(e:any){toast(e.message,true);await load(true)}
}
</script>
<template>
  <section class="page">
    <div class="flex items-center justify-between mb-4"><h2>{{view==='backlog'?'بک‌لاگ پروژه':'اسپرینت‌ها'}}</h2>
      <button v-if="admin" class="outline" @click="creating=!creating"><Plus/>اسپرینت جدید</button></div>
    <form v-if="creating" class="block-box mb-4" @submit.prevent="act('create')">
      <div class="fields"><label>نام<input v-model="draft.name" maxlength="90" required></label><label>هدف<input v-model="draft.goal" maxlength="500"></label>
      <label>شروع<input type="date" v-model="draft.start" required></label><label>پایان<input type="date" :min="draft.start" v-model="draft.end" required></label></div>
      <button class="primary mt-4">ایجاد اسپرینت</button>
    </form>
    <template v-if="view==='backlog'">
      <p class="muted mb-4">تسک‌های باز بدون اسپرینت · {{num(backlog.length)}} مورد</p>
      <div class="row" v-for="(t,i) in backlog" :key="t.id">
        <template v-if="editable">
          <button :disabled="!i" aria-label="اولویت بالاتر" @click="move(t,t.stage,backlog[i-1]?.id,true)"><ArrowUp/></button>
          <button :disabled="i===backlog.length-1" aria-label="اولویت پایین‌تر" @click="move(t,t.stage,backlog[i+2]?.id,true)"><ArrowDown/></button>
        </template>
        <button class="grow justify-start" @click="openTask(t)"><bdi class="muted">{{project!.code}}-{{t.number}}</bdi>{{t.title}}</button>
        <select v-if="editable" class="fit" aria-label="انتقال به اسپرینت" @change="plan(t,Number(($event.target as HTMLSelectElement).value))"><option value="">انتقال به…</option><option v-for="s in board!.sprints.filter(s=>s.state!=='closed')" :key="s.id" :value="s.id">{{s.name}}</option></select>
      </div>
      <div class="empty" v-if="!backlog.length">بک‌لاگ خالی است.</div>
    </template>
    <template v-else>
      <article v-for="s in board!.sprints" :key="s.id" class="block-box mb-4">
        <div class="flex flex-wrap gap-3 items-center"><h3>{{s.name}}</h3><span class="tag" :class="s.state==='active'?'mint':'purple'">{{s.state==='active'?'فعال':s.state==='planned'?'برنامه‌ریزی':'پایان‌یافته'}}</span>
          <small>{{date(s.start,true)}} تا {{date(s.end,true)}}</small><div class="grow"/>
          <button v-if="admin&&s.state==='planned'" class="outline" @click="act('start',s.id)"><Play/>شروع</button>
          <button v-if="admin&&s.state==='active'" class="outline" @click="closing=s.id;revision=board!.revision"><CircleCheck/>پایان اسپرینت</button>
        </div>
        <p class="mt-2">{{s.goal}}</p>
        <p class="muted my-2">{{num(rows(s).filter(t=>t.stage__done).length)}} از {{num(rows(s).length)}} تسک انجام شده · {{sum(rows(s).filter(t=>t.stage__done))}} از {{sum(rows(s))}} امتیاز · {{num(rows(s).filter(t=>t.points===null).length)}} بدون تخمین</p>
        <div class="warning" v-if="closing===s.id">مقصد {{num(rows(s).filter(t=>!t.stage__done).length)}} کار ناتمام
          <select class="fit" v-model="dest"><option :value="null">بک‌لاگ</option><option v-for="p in planned" :key="p.id" :value="p.id">{{p.name}}</option></select>
          <button class="primary" @click="act('complete',s.id)">تأیید پایان</button><button @click="closing=undefined">انصراف</button>
        </div>
        <template v-if="s.state==='closed'"><div class="row" v-for="r in s.report" :key="r.number">{{r.title}} · {{r.stage__title}} · {{r.points??'—'}}</div></template>
        <template v-else><div class="row" v-for="t in items(s)" :key="t.id"><button class="grow justify-start" @click="openTask(t)">{{t.title}}</button><span>{{stage(t.stage)?.title}}</span><button v-if="editable&&!stage(t.stage)?.done" class="link" @click="plan(t,null)">بازگشت به بک‌لاگ</button></div>
        <button v-if="editable" class="link mt-2" @click="openTask(undefined,{sprint:s.id})"><Plus/>تسک جدید</button></template>
      </article>
    </template>
  </section>
</template>
