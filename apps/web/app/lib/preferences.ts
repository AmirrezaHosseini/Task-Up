import { computed, ref, watch } from 'vue'
import fa from './fa.json'

function read(key:string, fallback:string) {
  try {return localStorage.getItem('cu.'+key) || fallback} catch {return fallback}
}

export const language = ref<'en'|'fa'>(read('language','en')==='fa'?'fa':'en')
export const dark = ref(read('theme','light')==='dark')
export const locale = computed(()=>language.value==='fa'?'fa-IR':'en-US')
export function tr(key:keyof typeof fa) {
  return language.value==='fa'?fa[key]:key
}

watch([language,dark], ([lang,isDark])=>{
  const theme = isDark?'dark':'light'
  const root=document.documentElement
  root.lang=lang
  root.dir=lang==='fa'?'rtl':'ltr'
  root.dataset.theme=theme
  try {
    localStorage.setItem('cu.language',lang)
    localStorage.setItem('cu.theme',theme)
  } catch { /* Per-tab preferences still work without storage. */ }
}, {immediate:true})

// Only translate built-in statuses, server messages and system events.
// Project content, comments and user-defined names stay in their original language.
const builtins=new Map(Object.entries(fa).map(([en,original])=>[original,en]))
export function statusTitle(value:string|undefined){
  if(!value || language.value==='fa')return value
  return ['برای انجام','در حال انجام','در بررسی','انجام‌شده'].includes(value)?builtins.get(value):value
}
export function activity(text:string) {
  if(language.value==='fa')return text
  return text.split(' · ').map(part=>{
    if(part.startsWith('مسئولان ← ')){
      const users=part.slice('مسئولان ← '.length)
      return 'Assignees → '+(users==='بدون مسئول'?'Unassigned':users.replaceAll('، ', ', '))
    }
    if(part.startsWith('انتقال به ')){
      const target=part.slice('انتقال به '.length)
      return 'Moved to '+(target==='بک‌لاگ'?'Backlog':target)
    }
    if(part.includes(' ← '))return part.split(' ← ').map(statusTitle).join(' → ')
    return builtins.get(part)??part
  }).join(' · ')
}
export function serverError(text:string) {
  if(language.value==='fa')return text
  return builtins.get(text)??(/[\u0600-\u06ff]/.test(text)?'Please check the information you entered.':text)
}
