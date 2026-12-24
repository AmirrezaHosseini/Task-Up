import { tr, locale, serverError } from './preferences'
import { computed, reactive, ref } from 'vue'

export type Person = {id:number,name:string,role:string}
export type Stage = {id:number,title:string,done:boolean}
export type Task = {
  id:number, project:number, version:number, number:number, title:string, description:string,
  stage:number, assignees:number[], kind:string, priority:string, label:string, points:number|null,
  due:string|null, sprint:number|null, parent:number|null, blocker:string, author:number,
  archived:boolean, backlog_rank:number, comments:number, documents:number[]
}
export type Sprint = {id:number,name:string,goal:string,start:string,end:string,state:string,report:Report[]}
export type Report = {number:number,title:string,points:number|null,stage__done:boolean,stage__title:string}
export type Doc = {id:number,title:string,version:number,parent_id:number|null,archived:boolean}
export type Project = {id:number,code:string,name:string,workspace:string,workspace_id:number,owner:boolean}
type Board = {role:string,revision:number,stages:Stage[],members:Person[],sprints:Sprint[],tasks:Task[],documents:Doc[]}
type Notice = {id:number,entry__task_id:number,entry__task__project_id:number,entry__task__title:string,entry__text:string,entry__comment:boolean,entry__user__first_name:string}
type Account = {user:{id:number,name:string,email:string}|null,projects:Project[],notices:Notice[],telegram?:string}
export const account=ref<Account>({user:null,projects:[],notices:[]})
export const project=ref<Project>()
export const board=ref<Board>()
export const view=ref('board'), panel=ref(''), ready=ref(false), isOffline=ref(false)
export const editable=computed(()=>!!board.value && board.value.role!=='viewer')
export const admin=computed(()=>['owner','admin'].includes(board.value?.role||''))
export const currentSprint=computed(()=>board.value?.sprints.find(s=>s.state==='active'))
export const activeTasks=computed(()=>board.value?.tasks.filter(t=>!t.archived)||[])
export const selected=ref<number|null>(null), draft=ref<Partial<Task>>({}), docId=ref<number>()
export const dirtyDoc=ref(false)
export const priorities=computed<Record<string,string>>(()=>({urgent:tr('Urgent'),high:tr('High'),normal:tr('Normal'),low:tr('Low')}))
export const kinds=computed<Record<string,string>>(()=>({task:tr('Task'),bug:tr('Bug'),story:tr('User story')}))
export const roles=computed<Record<string,string>>(()=>({owner:tr('Owner'),admin:tr('Admin'),member:tr('Member'),viewer:tr('Viewer')}))
export const num=(n:number)=>n.toLocaleString(locale.value)
export const date=(s?:string|null,full=false)=>s?new Date(s).toLocaleDateString(locale.value,{day:'numeric',month:'short',year:full?'numeric':undefined,timeZone:'Asia/Tehran'}):''
export const today=()=>new Intl.DateTimeFormat('sv-SE',{timeZone:'Asia/Tehran'}).format(new Date())
export const normalize=(s:string)=>s.toLowerCase().replaceAll('ي','ی').replaceAll('ك','ک').replaceAll('‌',' ').trim()
export const person=(id:number)=>board.value?.members.find(p=>p.id===id)
export const stage=(id:number)=>board.value?.stages.find(p=>p.id===id)
export const task=(id:number|null)=>board.value?.tasks.find(t=>t.id===id)
export const filters=reactive({q:'',owner:0,priority:'',stage:0,due:'',sprint:0})
export const filtered=computed(()=>Object.values(filters).some(Boolean))
export function reset(){Object.assign(filters,{q:'',owner:0,priority:'',stage:0,due:'',sprint:0})}
export const shown=computed(()=>activeTasks.value.filter(t=>
  (!filters.q || normalize(t.title+' '+project.value?.code+'-'+t.number+' '+t.label).includes(normalize(filters.q))) &&
  (!filters.owner || (filters.owner===-1?!t.assignees.length:t.assignees.includes(filters.owner))) &&
  (!filters.stage || t.stage===filters.stage) && (!filters.priority || t.priority===filters.priority) &&
  (!filters.sprint || (filters.sprint===-1?!t.sprint:t.sprint===filters.sprint)) &&
  (!filters.due || (filters.due==='late'?t.due&&t.due<today()&&!stage(t.stage)?.done:t.due===today())) &&
  (view.value!=='mine'||t.assignees.includes(account.value.user!.id))
))
export const message=ref(''), error=ref(false)
let timer:ReturnType<typeof setTimeout>
export function toast(text:string,bad=false){
  clearTimeout(timer); message.value=text;error.value=bad
  timer=setTimeout(()=>message.value='',bad?6500:2600)
}
export async function api<T=any>(path:string,method='GET',data?:unknown):Promise<T>{
  const csrf=document.cookie.split('; ').find(s=>s.startsWith('cu_csrf='))?.split('=')[1]||''
  const res=await fetch('/api/v1/'+path,{method,headers:{'X-CSRFToken':csrf,'Content-Type':'application/json'},
    body:data===undefined?undefined:JSON.stringify(data),cache:'no-store'}).catch(()=>{throw Error(tr('Could not connect to the server.'))})
  const obj=await res.json().catch(()=>({}))
  if(!res.ok){
    let text=Object.values(obj).flat().join(' ')
    if(res.status===404)text=tr('Item not found or unavailable to your account.')
    if(res.status===403)text=tr('Access denied or session expired.')
    throw Error(serverError(text)||tr('Request failed. Please try again.'))
  }
  return obj
}
export const base=()=> 'projects/'+project.value!.id+'/'
export async function load(force=false){
  if(!project.value)return
  const p=project.value.id
  const b=await api<Board & {unchanged?:boolean}>(base()+(!force&&board.value?'?revision='+board.value.revision:''))
  if(p===project.value?.id&&!b.unchanged&&(!board.value||b.revision>=board.value.revision))board.value=b
}
export async function refresh(){
  const session=await api<Account>('session')
  account.value=session
  if(project.value&&!session.projects?.some(p=>p.id===project.value?.id)){
    project.value=undefined;board.value=undefined;panel.value='';selected.value=null;dirtyDoc.value=false
    if(session.user&&session.projects.length)await switchProject(session.projects[0]!)
  }
}
export function guard(){if(dirtyDoc.value){toast(tr('Save or discard your draft first.'),true);return false}return true}
export function navigate(tab:string){
  if(!guard())return
  view.value=tab;panel.value='';selected.value=null
  syncURL()
}
export function syncURL(){
  const q=new URLSearchParams()
  if(project.value)q.set('p',String(project.value.id))
  if(selected.value)q.set('task',String(selected.value))
  if(view.value==='docs'&&docId.value)q.set('doc',String(docId.value))
  window.history.replaceState(null,'','?'+q)
}
export async function switchProject(p:Project){
  if(!guard())return
  board.value=undefined;project.value=p;docId.value=undefined;reset();navigate('board')
  await load(true)
}
export function openTask(t?:Task,seed:Partial<Task>={}){
  if(!guard())return
  selected.value=t?.id??0
  draft.value=t?JSON.parse(JSON.stringify(t)):{title:'',description:'',assignees:[],priority:'normal',kind:'task',
      stage:board.value!.stages.find(s=>!s.done)!.id,points:null,due:null,blocker:'',label:'',sprint:filters.sprint>0?filters.sprint:null,...seed}
  panel.value='task';syncURL()
}
export function closePanel(){panel.value='';selected.value=null;syncURL()}
export function openDoc(id?:number){
  if(!guard())return
  docId.value=id;navigate('docs')
}
export async function write(path:string,data:unknown,method='POST'){
  const result=await api(base()+path,method,data)
  await load(true)
  return result
}
let moving=false
export async function move(t:Task,to:number,before?:number|null,backlog=false){
  if(moving||!editable.value||t.id===before)return
  moving=true
  const b=board.value!, old=b.tasks
  const payload:any={version:t.version}
  if(backlog)payload.backlog_before=before??null
  else{
    payload.stage=to
    if(!filtered.value && view.value==='board')payload.before=before??null
    const arr=old.filter(v=>v.id!==t.id)
    const at=arr.findIndex(v=>v.id===before)
    arr.splice(at<0?arr.length:at,0,{...t,stage:to});b.tasks=arr
  }
  try{await write('tasks/'+t.id,payload,'PATCH')}
  catch(e:any){b.tasks=old;toast(e.message,true);await load(true).catch(()=>isOffline.value=true)}
  finally{moving=false}
}
export async function poll(){
  try{
    await refresh()
    if(account.value.user&&!moving)await load()
    isOffline.value=false
  }catch{isOffline.value=true}
}
