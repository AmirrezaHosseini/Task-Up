<script setup lang="ts">
import { account, api, toast } from '../lib/store'
import { language } from '../lib/preferences'
import { Copy, Send } from 'lucide-vue-next'
const fa = computed(()=>language.value==='fa')
const state = ref<{chat:number|null,code?:string}>()
const busy = ref(false)
const copied = ref(false)
let timer:number
async function sync(method='GET'){
  if(busy.value)return
  busy.value=true
  try{
    const next=await api<{chat:number|null,code?:string}>('telegram',method)
    if(method!=='GET'||next.chat||!state.value)state.value=next
    if(method!=='GET')copied.value=false
    if(next.code){
      window.clearTimeout(timer)
      timer=window.setTimeout(()=>{if(state.value)state.value.code=undefined},300000)
    }
  }catch(e:any){toast(e.message,true)}
  finally{busy.value=false}
}
async function copy(){
  try{
    await navigator.clipboard.writeText('/link '+state.value?.code)
    copied.value=true
  }catch{toast(fa.value?'متن را دستی کپی کنید':'Select and copy the command manually.',true)}
}
onMounted(()=>{sync();window.addEventListener('focus',check)})
function check(){if(state.value?.code)sync()}
onUnmounted(()=>{window.clearTimeout(timer);window.removeEventListener('focus',check)})
</script>
<template>
  <div class="flex flex-col gap-4">
    <h2 class="flex gap-2 items-center"><Send/> Telegram</h2>
    <p class="muted" dir="ltr">@{{account.telegram}} · {{account.user?.email}}</p>
    <template v-if="state?.chat">
      <p>{{fa?'حساب تلگرام متصل است':'Connected to Telegram'}} · {{state.chat}}</p>
      <button :disabled="busy" @click="sync('DELETE')">{{fa?'قطع اتصال':'Disconnect'}}</button>
    </template>
    <template v-else-if="state">
      <p>{{fa?'با اتصال، بات به پروژه‌های شما با سطح دسترسی فعلی‌تان دسترسی پیدا می‌کند. دستور یک‌بارمصرف را فقط در چت خصوصی بات بالا بفرستید. اعتبار آن پنج دقیقه است.':'Linking grants the bot your current project permissions. Send this single-use command only to the bot above in private chat. It expires in five minutes.'}}</p>
      <template v-if="state.code">
        <code class="rounded-lg p-3 select-all break-all" style="background:var(--nav)" dir="ltr">/link {{state.code}}</code>
        <button class="primary" @click="copy"><Copy/>{{copied?(fa?'کپی شد':'Copied'):(fa?'کپی دستور':'Copy command')}}</button>
        <button :disabled="busy" @click="sync()">{{fa?'بررسی اتصال':'Check connection'}}</button>
      </template>
      <button v-else class="primary" :disabled="busy" @click="sync('POST')">{{fa?'دریافت کد اتصال':'Generate pairing code'}}</button>
    </template>
  </div>
</template>
