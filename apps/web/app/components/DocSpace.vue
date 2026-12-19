<script setup lang="ts">
import { tr } from '../lib/preferences'
import { EditorContent, useEditor } from '@tiptap/vue-3'
import StarterKit from '@tiptap/starter-kit'
import { TaskItem, TaskList } from '@tiptap/extension-list'
import { Bold, Italic, Heading2, List, ListChecks, Link2, Code2, History, Plus, FileText, Archive, RotateCcw } from 'lucide-vue-next'
import { board, docId, dirtyDoc, activeTasks, api, base, write, editable, admin, openTask, syncURL, guard, normalize, toast, date, num, type Doc } from '../lib/store'
const title=ref(''),search=ref(''),version=ref(0),historyOpen=ref(false)
const saved=ref<'Saved'|'Saving…'|'Could not save'|'Title required'|'Unsaved changes'|'Version'>('Version')
const revisions=ref<{version:number,created:string,author__first_name:string}[]>([])
const docs=computed(()=>board.value!.documents.filter(d=>!d.archived))
const tree=computed(()=>{
  const rows:{doc:Doc,level:number}[]=[]
  function append(parent:number|null,level:number){
    for(const d of docs.value.filter(d=>d.parent_id===parent)){
      if(normalize(d.title).includes(normalize(search.value)))rows.push({doc:d,level})
      append(d.id,level+1)
    }
  }
  append(null,0)
  return rows
})
const related=computed(()=>activeTasks.value.filter(t=>t.documents.includes(docId.value!)))
let timer:number, saving=false, sequence=0
const editor=useEditor({extensions:[StarterKit.configure({heading:{levels:[1,2,3]},link:{openOnClick:false,autolink:false}}),TaskList,TaskItem],
  content:'',editable:editable.value,onUpdate:()=>changed()})
const actions=computed(()=>[
  [Bold,tr('Bold'),()=>editor.value?.chain().focus().toggleBold().run()],
  [Italic,tr('Italic'),()=>editor.value?.chain().focus().toggleItalic().run()],
  [Heading2,tr('Heading'),()=>editor.value?.chain().focus().toggleHeading({level:2}).run()],
  [List,tr('List'),()=>editor.value?.chain().focus().toggleBulletList().run()],
  [ListChecks,tr('Checklist'),()=>editor.value?.chain().focus().toggleTaskList().run()],
  [Code2,tr('Code'),()=>editor.value?.chain().focus().toggleCodeBlock().run()],
  [Link2,tr('Link'),()=>{const href=prompt(tr('Enter a link starting with https://'));if(href&&/^https?:\/\//i.test(href))editor.value?.chain().focus().setLink({href}).run()}],
] as const)
function changed(){
  if(!editable.value)return
  dirtyDoc.value=true;saved.value='Unsaved changes';clearTimeout(timer);timer=window.setTimeout(save,1000)
}
async function save(){
  if(saving||!dirtyDoc.value||!docId.value||!editor.value)return
  if(!title.value.trim()){saved.value='Title required';return}
  saved.value='Saving…';saving=true
  const body=editor.value.getJSON(),name=title.value
  try{
    const result=await write('documents/'+docId.value,{title:name,body,version:version.value},'PATCH')
    version.value=result.version
    if(name===title.value&&JSON.stringify(body)===JSON.stringify(editor.value.getJSON())){
      dirtyDoc.value=false;saved.value='Saved'
      revisions.value=(await api(base()+'documents/'+docId.value)).history
    }else changed()
  }catch(e:any){saved.value='Could not save';toast(e.message,true)}
  finally{saving=false}
}
async function show(id:number,old?:number,discard=false){
  if(!id||(!discard&&!guard())||saving)return
  const ticket=++sequence
  try{
    const data=await api(base()+'documents/'+id+(old?'?version='+old:''))
    if(ticket!==sequence||(!discard&&dirtyDoc.value))return
    clearTimeout(timer);dirtyDoc.value=false;docId.value=id;syncURL();title.value=data.title;historyOpen.value=false
    revisions.value=data.history
    if(!old)version.value=data.version
    editor.value?.commands.setContent(data.body,{emitUpdate:false})
    saved.value='Version'
    if(old){changed();await save()}
  }catch(e:any){toast(e.message,true)}
}
async function create(parent?:number){
  if(!guard())return
  const name=prompt(tr('New document title'))
  if(!name)return
  try{const d=await write('documents',{title:name,parent});await show(d.id)}catch(e:any){toast(e.message,true)}
}
async function archive(){
  if(!guard()||!confirm(tr('Archive this document?')))return
  try{await write('documents/'+docId.value,{version:version.value,archived:true},'PATCH')
    docId.value=undefined;syncURL();if(docs.value.length)await show(docs.value[0]!.id)
  }catch(e:any){toast(e.message,true)}
}
function warn(e:BeforeUnloadEvent){if(dirtyDoc.value){e.preventDefault();e.returnValue=true}}
watch(editor,ed=>{if(ed&&docs.value.length)show(docs.value.find(d=>d.id===docId.value)?.id??docs.value[0]!.id)},{immediate:true})
watch(editable,v=>editor.value?.setEditable(v,false))
watch(()=>docs.value.find(d=>d.id===docId.value)?.version,v=>{if(v&&!dirtyDoc.value&&v!==version.value&&docId.value)show(docId.value)})
onMounted(()=>window.addEventListener('beforeunload',warn))
onBeforeUnmount(()=>{clearTimeout(timer);window.removeEventListener('beforeunload',warn)})
</script>
<template>
  <div class="doc-space">
    <div class="doc-tree"><div class="flex items-center justify-between mb-3"><h3>{{tr('Pages')}}</h3><button v-if="editable" :aria-label="tr('New document')" @click="create()"><Plus/></button></div>
      <input v-model="search" type="search" :placeholder="tr('Search by title')">
      <button v-for="{doc,level} in tree" :key="doc.id" :class="{active:docId===doc.id}" :style="{paddingInlineStart:8+Math.min(level,6)*12+'px'}" @click="show(doc.id)"><FileText/>{{doc.title}}</button>
    </div>
    <div class="doc-paper" v-if="docId&&version">
      <div class="flex items-center flex-wrap gap-2"><small>{{tr(saved)}} {{saved==='Version'?num(version):''}}</small>
        <button v-if="dirtyDoc" class="link" @click="save">{{tr('Save')}}</button>
        <button v-if="dirtyDoc" class="danger" @click="show(docId,undefined,true)">{{tr('Discard draft')}}</button>
        <div class="grow"/><button v-if="editable" @click="create(docId)"><Plus/>{{tr('Subpage')}}</button><button @click="historyOpen=!historyOpen"><History/>{{tr('Versions')}}</button><button v-if="admin" :aria-label="tr('Archive document')" @click="archive"><Archive/></button>
      </div>
      <div v-if="historyOpen" class="block-box"><div class="row" v-for="r in revisions" :key="r.version">{{num(r.version)}} · {{r.author__first_name}} · {{date(r.created,true)}}<button v-if="editable&&r.version!==version" @click="show(docId,r.version)"><RotateCcw/>{{tr('Restore')}}</button></div></div>
      <input class="title-input" v-model="title" maxlength="120" :disabled="!editable" @input="changed" :aria-label="tr('Document title')">
      <div v-if="editable" class="editor-tools"><button v-for="[icon,name,run] in actions" :key="name" :title="name" :aria-label="name" @click="run()"><component :is="icon"/></button></div>
      <EditorContent :editor="editor"/>
      <hr><h3>{{tr('Linked tasks')}}</h3>
      <button class="row" v-for="t in related" :key="t.id" @click="openTask(t)">{{t.title}}</button>
    </div>
    <div class="empty" v-else>{{tr('Select a document.')}}</div>
  </div>
</template>
